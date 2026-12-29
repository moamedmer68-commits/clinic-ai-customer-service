"""US1: Branch-scoped patient search, distinct same-phone call+walk-in, atomic check-in race,
queue call race, 10-arrival latency benchmark and immediate revocation."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import statistics
import time
from uuid import uuid4

from sqlalchemy import text

from tests.run_clinic_shift.conftest import book_provisional_visit, fetch_slots


def test_us1_shared_phone_distinct_people_and_branch_scoping(clinic_shift_env):
    env, branches, shift_day = clinic_shift_env
    a1 = branches["a1_doc1"]
    a2 = branches["a2_doc1"]
    slots_a1 = fetch_slots(env, a1, shift_day)
    slots_a2 = fetch_slots(env, a2, shift_day)
    assert len(slots_a1) >= 2 and len(slots_a2) >= 1

    shared_phone = "+201005551234"
    # Call arrival and walk-in arrival share the exact same phone number in Branch A1.
    cp_call, appt_call = book_provisional_visit(
        env, a1, "receptionist_a", slots_a1[0], name="منى سمير", phone=shared_phone, source="phone"
    )
    cp_walkin, appt_walkin = book_provisional_visit(
        env, a1, "receptionist_a", slots_a1[1], name="أحمد سمير", phone=shared_phone, source="walk_in"
    )
    assert cp_call["id"] != cp_walkin["id"]
    assert cp_call["patient_id"] != cp_walkin["patient_id"]

    # Another patient with the SAME phone registered and booked ONLY in Branch A2 (same clinic).
    cp_other_branch, _ = book_provisional_visit(
        env, a2, "receptionist_a2_branch", slots_a2[0], name="عمر الزمالك", phone=shared_phone, source="walk_in"
    )

    # Branch A1 receptionist searches by shared phone: sees BOTH A1 people distinctly, ZERO A2 patients.
    search = env.call("GET", a1["path"] + "/patients?phone=01005551234", "receptionist_a")
    assert search.status_code == 200, search.text
    body = search.json()
    assert body["shared_phone_merge_policy"] == "never_merge"
    ids = {item["id"] for item in body["items"]}
    assert ids == {cp_call["id"], cp_walkin["id"]}
    assert cp_other_branch["id"] not in ids
    assert {item["display_name"] for item in body["items"]} == {"منى سمير", "أحمد سمير"}

    # Check-in issues sequential positive queue numbers #1 and #2.
    c1 = env.call(
        "POST",
        f"{a1['path']}/appointments/{appt_call['id']}/transition",
        "receptionist_a",
        data={"target_status": "checked_in"},
        headers={"If-Match": '"1"'},
    )
    assert c1.status_code == 200, c1.text
    assert c1.json()["appointment"]["queue_entry"]["number"] == 1
    assert c1.json()["appointment"]["queue_entry"]["display_token"] == "#1"

    c2 = env.call(
        "POST",
        f"{a1['path']}/appointments/{appt_walkin['id']}/transition",
        "receptionist_a",
        data={"target_status": "checked_in"},
        headers={"If-Match": '"1"'},
    )
    assert c2.status_code == 200, c2.text
    assert c2.json()["appointment"]["queue_entry"]["number"] == 2

    # Public queue view hides full patient identity.
    pub_q = env.call("GET", f"{a1['path']}/queue?day={shift_day.isoformat()}&view=public", "receptionist_a")
    assert pub_q.status_code == 200, pub_q.text
    for item in pub_q.json()["items"]:
        assert "patient_name" not in item
        assert "local_ref" not in item
        assert "appointment_id" not in item
        assert item["display_token"].startswith("#")


def test_us1_two_desks_checkin_race_and_queue_call_race(clinic_shift_env):
    env, branches, shift_day = clinic_shift_env
    a1 = branches["a1_doc1"]
    slots = fetch_slots(env, a1, shift_day)

    _, appt1 = book_provisional_visit(
        env, a1, "receptionist_a", slots[0], name="محمود حسن", phone="+201001112233", source="phone"
    )
    _, appt2 = book_provisional_visit(
        env, a1, "receptionist_a", slots[1], name="سارة علي", phone="+201001112244", source="walk_in"
    )

    # Race two reception desks checking in the SAME confirmed appointment simultaneously.
    def _race_checkin(actor: str):
        return env.call(
            "POST",
            f"{a1['path']}/appointments/{appt1['id']}/transition",
            actor,
            data={"target_status": "checked_in"},
            headers={"If-Match": '"1"'},
            key=f"race-{actor}-{uuid4().hex}",
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_race_checkin, "receptionist_a")
        f2 = pool.submit(_race_checkin, "receptionist_a2")
        r1, r2 = f1.result(), f2.result()

    codes = sorted([r1.status_code, r2.status_code])
    assert codes[0] == 200 and codes[1] in (409, 412), (r1.status_code, r1.text, r2.status_code, r2.text)

    with env.db.writer.begin() as db:
        q_count = db.scalar(
            text("SELECT count(*) FROM queue_entries WHERE appointment_id = :aid"),
            {"aid": appt1["id"]},
        )
    assert q_count == 1

    # Check in second appointment so two tickets (#1 and #2) are waiting.
    res2 = env.call(
        "POST",
        f"{a1['path']}/appointments/{appt2['id']}/transition",
        "receptionist_a",
        data={"target_status": "checked_in"},
        headers={"If-Match": '"1"'},
    )
    assert res2.status_code == 200
    winner = r1 if r1.status_code == 200 else r2
    entry1_id = winner.json()["appointment"]["queue_entry"]["id"]
    entry2_id = res2.json()["appointment"]["queue_entry"]["id"]

    # Race two desks calling waiting tickets for the same doctor simultaneously -> at most one ticket advances!
    def _race_call(actor: str, entry_id: str):
        return env.call(
            "POST",
            f"{a1['path']}/queue/{entry_id}/call",
            actor,
            data={"action": "call"},
            headers={"If-Match": '"1"'},
            key=f"call-{actor}-{uuid4().hex}",
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        c1 = pool.submit(_race_call, "receptionist_a", entry1_id)
        c2 = pool.submit(_race_call, "receptionist_a2", entry2_id)
        rc1, rc2 = c1.result(), c2.result()

    call_codes = sorted([rc1.status_code, rc2.status_code])
    assert call_codes == [200, 409], (rc1.status_code, rc1.text, rc2.status_code, rc2.text)

    with env.db.writer.begin() as db:
        called_count = db.scalar(
            text("SELECT count(*) FROM queue_entries WHERE branch_id = :b AND status = 'called'"),
            {"b": a1["branch"]},
        )
    assert called_count == 1


def test_us1_ten_arrivals_median_checkin_benchmark_and_revocation(clinic_shift_env):
    env, branches, shift_day = clinic_shift_env
    a1 = branches["a1_doc1"]
    slots = fetch_slots(env, a1, shift_day)
    assert len(slots) >= 10

    appts = []
    for idx in range(10):
        _, appt = book_provisional_visit(
            env,
            a1,
            "receptionist_a",
            slots[idx],
            name=f"مريض تجريبي {idx + 1}",
            phone=f"+20100999{idx:04d}",
            source="walk_in" if idx % 2 else "phone",
        )
        appts.append(appt)

    durations: list[float] = []
    numbers: list[int] = []
    for appt in appts:
        t0 = time.perf_counter()
        res = env.call(
            "POST",
            f"{a1['path']}/appointments/{appt['id']}/transition",
            "receptionist_a",
            data={"target_status": "checked_in"},
            headers={"If-Match": '"1"'},
        )
        elapsed = time.perf_counter() - t0
        assert res.status_code == 200, res.text
        durations.append(elapsed)
        numbers.append(res.json()["appointment"]["queue_entry"]["number"])

    assert numbers == list(range(1, 11))
    assert statistics.median(durations) <= 20.0

    # Revoke receptionist_a's branch grant -> VERY NEXT search & agenda requests are immediately denied (404)!
    with env.db.writer.begin() as db:
        db.execute(
            text(
                "UPDATE user_roles SET revoked_at = clock_timestamp() "
                "WHERE user_id = :uid AND branch_id = :bid AND revoked_at IS NULL"
            ),
            {"uid": env.actors["receptionist_a"].id, "bid": a1["branch"]},
        )

    denied_search = env.call("GET", a1["path"] + "/patients?q=مريض", "receptionist_a")
    assert denied_search.status_code == 404
    denied_agenda = env.call("GET", a1["path"] + f"/appointments?day={shift_day.isoformat()}", "receptionist_a")
    assert denied_agenda.status_code == 404
