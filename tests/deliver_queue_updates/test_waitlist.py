from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest
from sqlalchemy import text

from tests.deliver_queue_updates.conftest import migrate
from tests.reserve_and_move_visits.conftest import _seed_patient, fetch_slots, terms_from_slot
from tests.run_clinic_shift.conftest import book_provisional_visit


def test_match_100_replays_oldest_one_offer_and_review_only(queue_env):
    env, scope, day = queue_env
    path = scope["path"]
    _seed_patient(env, "wait_second", "Synthetic Second")
    slot = fetch_slots(env, scope, day)[0]
    starts = datetime.fromisoformat(slot["starts_at"])
    body = {"service_id": scope["service"], "earliest": (starts - timedelta(hours=1)).isoformat(),
            "latest": (starts + timedelta(hours=1)).isoformat()}
    older = env.call("POST", path + "/waitlist", "patient_p", data=body, key="first")
    assert older.status_code == 201, older.text
    replay = env.call("POST", path + "/waitlist", "patient_p", data=body, key="first")
    assert replay.json()["id"] == older.json()["id"]
    mismatch = env.call(
        "POST", path + "/waitlist", "patient_p",
        data={**body, "latest": (starts + timedelta(hours=2)).isoformat()}, key="first",
    )
    assert mismatch.status_code == 409

    younger = env.call("POST", path + "/waitlist", "wait_second", data=body)
    assert younger.status_code == 201, younger.text

    _, visit = book_provisional_visit(env, scope, "receptionist_a", slot, name="Synthetic Release", phone="+201002224888")
    canceled = env.call("POST", f"{path}/appointments/{visit['id']}/cancel", "receptionist_a",
                        data={"expected_policy_version": visit["policy_version"], "reason_code": "patient_change"},
                        headers={"If-Match": '"1"'})
    assert canceled.status_code == 200, canceled.text

    # Patient cannot invoke branch-scoped staff matching.
    assert env.call("POST", path + "/waitlist/match", "patient_p", data={"slot_id": slot["id"]}).status_code == 403

    def run_match(n):
        actor = "receptionist_a" if n % 2 else "receptionist_a2"
        response = env.call("POST", path + "/waitlist/match", actor, data={"slot_id": slot["id"]})
        assert response.status_code == 200, response.text
        return response.json()

    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = list(pool.map(run_match, range(100)))
    assert outcomes.count({"outcome": "offered"}) == 1
    assert outcomes.count({"outcome": "already_offered"}) == 99

    waiting = env.call("GET", path + "/waitlist", "patient_p").json()["items"][0]
    assert waiting["status"] == "offered" and waiting["id"] == older.json()["id"]
    own_url = f"{path}/waitlist/{waiting['id']}/accept"
    headers = {"If-Match": f'"{waiting["version"]}"'}
    assert env.call("POST", own_url, "wait_second", headers=headers).status_code == 404
    assert env.call("POST", own_url, "patient_p", headers={"If-Match": '"99"'}).status_code == 412

    accepted = env.call("POST", own_url, "patient_p", headers=headers)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["review"]["slot_id"] == slot["id"]
    assert accepted.json()["entry"]["status"] == "accepted"
    assert env.call("POST", own_url, "patient_p", headers=headers).json() == accepted.json()
    with env.db.writer.begin() as db:
        assert db.scalar(text("SELECT count(*) FROM appointments")) == 1
        assert db.scalar(text("SELECT count(*) FROM notifications WHERE template = 'waitlist_offer'")) == 1
        db.execute(text("""
            UPDATE waiting_lists SET offered_at = statement_timestamp() - interval '6 minutes',
                                     offer_until = statement_timestamp() - interval '1 minute'
            WHERE id = :id
        """), {"id": waiting["id"]})
    assert env.call("POST", own_url, "patient_p", headers=headers).status_code == 410
    assert run_match(0) == {"outcome": "offered"}
    assert env.call("GET", path + "/waitlist", "wait_second").json()["items"][0]["status"] == "offered"

    with pytest.raises(RuntimeError, match="Preserve Feature 015"):
        migrate(env.db, "downgrade", "012_ground_clinic_reception")


def test_priority_order_decline_leave_and_lost_capacity_protection(queue_env):
    env, scope, day = queue_env
    path = scope["path"]
    _seed_patient(env, "wait_high", "Synthetic Priority")
    _seed_patient(env, "wait_third", "Synthetic Third")
    slot = fetch_slots(env, scope, day)[0]
    starts = datetime.fromisoformat(slot["starts_at"])
    body = {"service_id": scope["service"], "earliest": (starts - timedelta(hours=1)).isoformat(),
            "latest": (starts + timedelta(hours=1)).isoformat()}

    first = env.call("POST", path + "/waitlist", "patient_p", data=body)
    high = env.call("POST", path + "/waitlist", "wait_high", data=body)
    third = env.call("POST", path + "/waitlist", "wait_third", data=body)
    assert first.status_code == high.status_code == third.status_code == 201

    # Give wait_high a higher explicit priority than the earlier patient_p entry.
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE waiting_lists SET priority = 5 WHERE id = :id"), {"id": high.json()["id"]})

    # Third patient leaves before matching and must never be offered.
    left = env.call(
        "POST", f"{path}/waitlist/{third.json()['id']}/leave", "wait_third",
        headers={"If-Match": f'"{third.json()["version"]}"'},
    )
    assert left.status_code == 200 and left.json()["entry"]["status"] == "left"

    # Release the slot via cancellation, then match.
    _, visit = book_provisional_visit(env, scope, "receptionist_a", slot, name="Synthetic Release", phone="+201002224889")
    assert env.call(
        "POST", f"{path}/appointments/{visit['id']}/cancel", "receptionist_a",
        data={"expected_policy_version": visit["policy_version"], "reason_code": "patient_change"},
        headers={"If-Match": '"1"'},
    ).status_code == 200

    assert env.call("POST", path + "/waitlist/match", "receptionist_a", data={"slot_id": slot["id"]}).json() == {
        "outcome": "offered"
    }
    high_row = env.call("GET", path + "/waitlist", "wait_high").json()["items"][0]
    assert high_row["status"] == "offered"

    # wait_high declines -> slot can immediately rematch to patient_p.
    declined = env.call(
        "POST", f"{path}/waitlist/{high_row['id']}/decline", "wait_high",
        headers={"If-Match": f'"{high_row["version"]}"'},
    )
    assert declined.status_code == 200 and declined.json()["entry"]["status"] == "declined"
    # Terminal declined entry cannot be turned into left.
    assert env.call(
        "POST", f"{path}/waitlist/{high_row['id']}/leave", "wait_high",
        headers={"If-Match": f'"{declined.json()["entry"]["version"]}"'},
    ).status_code == 409

    assert env.call("POST", path + "/waitlist/match", "receptionist_a", data={"slot_id": slot["id"]}).json() == {
        "outcome": "offered"
    }
    offered = env.call("GET", path + "/waitlist", "patient_p").json()["items"][0]
    assert offered["status"] == "offered"

    # Offer alone never reserves capacity: another patient books the slot directly via Feature 009.
    direct = env.call(
        "POST", path + "/appointments", "wait_third",
        data={**terms_from_slot(scope, slot), "slot_id": slot["id"], "source": "online"},
    )
    assert direct.status_code == 201, direct.text

    # Accepting the now-taken slot fails truthfully with 409 conflict.
    lost = env.call(
        "POST", f"{path}/waitlist/{offered['id']}/accept", "patient_p",
        headers={"If-Match": f'"{offered["version"]}"'},
    )
    assert lost.status_code == 409
