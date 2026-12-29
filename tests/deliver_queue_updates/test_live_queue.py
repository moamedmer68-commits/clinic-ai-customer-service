from sqlalchemy import text

from tests.reserve_and_move_visits.conftest import _seed_patient, fetch_slots, terms_from_slot


def booked_patient(env, scope, slot, actor):
    appt = env.call("POST", scope["path"] + "/appointments", actor,
                    data={**terms_from_slot(scope, slot), "slot_id": slot["id"], "source": "online"})
    assert appt.status_code == 201, appt.text
    return appt.json()["receipt"]


def check_in(env, path, appt):
    response = env.call("POST", f"{path}/appointments/{appt['id']}/transition", "receptionist_a",
                        data={"target_status": "checked_in"}, headers={"If-Match": f'"{appt["version"]}"'})
    assert response.status_code == 200, response.text
    return response.json()["appointment"]["queue_entry"]


def test_reconnect_current_self_only_and_revoke_staff(queue_env):
    env, scope, day = queue_env
    _seed_patient(env, "wait_foreign", "Synthetic Other")
    slots = fetch_slots(env, scope, day)
    first = booked_patient(env, scope, slots[0], "wait_foreign")
    second = booked_patient(env, scope, slots[1], "patient_p")
    first_turn = check_in(env, scope["path"], first)
    assert first_turn["number"] == 1
    turn = check_in(env, scope["path"], second)
    assert turn["number"] == 2

    # One number per arrival: repeated check-in transition does not issue a duplicate number.
    repeat_checkin = env.call(
        "POST", f"{scope['path']}/appointments/{second['id']}/transition", "receptionist_a",
        data={"target_status": "checked_in"}, headers={"If-Match": f'"{turn["version"]}"'},
    )
    assert repeat_checkin.status_code in (409, 412)

    endpoint = f"/me/queue/{second['public_reference']}"
    assert env.call("GET", endpoint, None).status_code == 401
    view = env.call("GET", endpoint, "patient_p")
    assert view.status_code == 200, view.text
    assert view.headers["cache-control"] == "no-store"
    assert view.json().keys() == {"number", "people_ahead", "status", "range", "as_of"}
    assert view.json()["people_ahead"] == 1 and view.json()["range"] is None
    assert "Synthetic Other" not in view.text
    assert env.call("GET", endpoint, "wait_foreign").status_code == 404
    assert env.call("GET", "/me/queue/CD-0000000000", "wait_foreign").json()["error"] == env.call(
        "GET", endpoint, "wait_foreign").json()["error"]

    current_queue = env.call("POST", f"{scope['path']}/queue/{turn['id']}/call", "receptionist_a",
                             data={"action": "call"}, headers={"If-Match": f'"{turn["version"]}"'})
    assert current_queue.status_code == 200, current_queue.text
    resumed = env.call("GET", endpoint, "patient_p").json()
    assert resumed["status"] == "called" and resumed["as_of"] > view.json()["as_of"]

    staff_path = scope["path"] + "/queue/events"
    assert env.call("GET", staff_path, "patient_p").status_code == 403
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE queue_entries SET local_day = (clock_timestamp() AT TIME ZONE 'Africa/Cairo')::date"))
    staff_view = env.call("GET", staff_path, "receptionist_a")
    assert staff_view.status_code == 200, staff_view.text
    assert staff_view.headers["cache-control"] == "no-store"
    assert [item["number"] for item in staff_view.json()["items"]] == [1, 2]
    assert all(set(item.keys()) == {"id", "number", "status", "version", "delay_minutes"} for item in staff_view.json()["items"])
    assert "Synthetic Other" not in staff_view.text

    with env.db.writer.begin() as db:
        db.execute(text("UPDATE user_roles SET revoked_at=clock_timestamp() WHERE user_id=:actor"),
                   {"actor": env.actors["receptionist_a"].id})
    assert env.call("GET", staff_path, "receptionist_a").status_code == 404
