"""US2: Assigned doctor start/complete visit, receptionist separation of duties,
15-minute no-show grace rule, check-in vs no-show race, opaque cross-clinic busy intervals,
and doctor provisional-patient creation refusal."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import text

from tests.run_clinic_shift.conftest import book_provisional_visit, fetch_slots


def test_us2_doctor_starts_completes_and_receptionist_blocked(clinic_shift_env):
    env, branches, shift_day = clinic_shift_env
    a1_d1 = branches["a1_doc1"]
    a1_d2 = branches["a1_doc2"]
    b1_d1 = branches["b1_doc1"]

    slots_d1 = fetch_slots(env, a1_d1, shift_day)
    slots_d2 = fetch_slots(env, a1_d2, shift_day)
    slots_b1 = fetch_slots(env, b1_d1, shift_day)

    _, appt_d1 = book_provisional_visit(
        env, a1_d1, "receptionist_a", slots_d1[0], name="حسام الدين", phone="+201112223344", source="phone"
    )
    _, appt_d2 = book_provisional_visit(
        env, a1_d2, "receptionist_a", slots_d2[0], name="رنا وائل", phone="+201112223355", source="walk_in"
    )
    # Same doctor_1 also has a booking at Clinic B (different tenant!) on the same day.
    _, appt_other_clinic = book_provisional_visit(
        env, b1_d1, "owner_b", slots_b1[0], name="عميل عيادة بيتا السري", phone="+201119998877", source="phone"
    )
    assert appt_other_clinic["status"] == "confirmed"

    # Doctor role alone CANNOT create provisional patients (403)!
    doc_reg = env.call(
        "POST",
        a1_d1["path"] + "/patients",
        "doctor_1",
        data={"display_name": "محاولة دكتور", "phone": "+201110000000"},
    )
    assert doc_reg.status_code == 403

    # Check in doctor_1's patient as receptionist.
    chk = env.call(
        "POST",
        f"{a1_d1['path']}/appointments/{appt_d1['id']}/transition",
        "receptionist_a",
        data={"target_status": "checked_in"},
        headers={"If-Match": '"1"'},
    )
    assert chk.status_code == 200, chk.text
    assert chk.json()["appointment"]["version"] == 2

    # Receptionist CANNOT start care, complete care, or mark checked-in patient no-show!
    for target, expected_code in (("in_service", 403), ("completed", 403), ("no_show", 409)):
        res = env.call(
            "POST",
            f"{a1_d1['path']}/appointments/{appt_d1['id']}/transition",
            "receptionist_a",
            data={"target_status": target},
            headers={"If-Match": '"2"'},
        )
        assert res.status_code == expected_code, (target, res.status_code, res.text)

    # Unassigned doctor_2 CANNOT touch doctor_1's appointment (404 indistinguishable).
    unassigned = env.call(
        "POST",
        f"{a1_d1['path']}/appointments/{appt_d1['id']}/transition",
        "doctor_2",
        data={"target_status": "in_service"},
        headers={"If-Match": '"2"'},
    )
    assert unassigned.status_code == 404

    # Assigned doctor_1 starts visit (checked_in -> in_service) and completes (in_service -> completed).
    start = env.call(
        "POST",
        f"{a1_d1['path']}/appointments/{appt_d1['id']}/transition",
        "doctor_1",
        data={"target_status": "in_service"},
        headers={"If-Match": '"2"'},
    )
    assert start.status_code == 200, start.text
    assert start.json()["appointment"]["status"] == "in_service"
    assert start.json()["appointment"]["queue_entry"]["status"] == "serving"

    # While in_service, receptionist still cannot complete or mark no-show.
    assert env.call(
        "POST",
        f"{a1_d1['path']}/appointments/{appt_d1['id']}/transition",
        "receptionist_a",
        data={"target_status": "completed"},
        headers={"If-Match": '"3"'},
    ).status_code == 403
    assert env.call(
        "POST",
        f"{a1_d1['path']}/appointments/{appt_d1['id']}/transition",
        "receptionist_a",
        data={"target_status": "no_show"},
        headers={"If-Match": '"3"'},
    ).status_code == 409

    finish = env.call(
        "POST",
        f"{a1_d1['path']}/appointments/{appt_d1['id']}/transition",
        "doctor_1",
        data={"target_status": "completed"},
        headers={"If-Match": '"3"'},
    )
    assert finish.status_code == 200, finish.text
    assert finish.json()["appointment"]["status"] == "completed"
    assert finish.json()["appointment"]["queue_entry"]["status"] == "done"

    # After completion, receptionist still cannot mark no-show.
    assert env.call(
        "POST",
        f"{a1_d1['path']}/appointments/{appt_d1['id']}/transition",
        "receptionist_a",
        data={"target_status": "no_show"},
        headers={"If-Match": '"4"'},
    ).status_code == 409

    # Doctor agenda shows ONLY doctor_1's assigned visit (never doctor_2's) + opaque other-clinic busy interval!
    doc_agenda = env.call("GET", f"{a1_d1['path']}/appointments?day={shift_day.isoformat()}", "doctor_1")
    assert doc_agenda.status_code == 200, doc_agenda.text
    payload = doc_agenda.json()
    assert [row["id"] for row in payload["items"]] == [appt_d1["id"]]
    assert payload["items"][0]["status"] == "completed"
    assert appt_d2["id"] not in [row["id"] for row in payload["items"]]

    assert len(payload["busy_intervals"]) == 1
    busy = payload["busy_intervals"][0]
    assert set(busy.keys()) == {"starts_at", "ends_at", "busy_from", "busy_until", "kind"}
    assert busy["kind"] == "other_clinic_busy"
    assert "بيتا" not in doc_agenda.text
    assert "Maadi" not in doc_agenda.text


def test_us2_no_show_grace_window_race_and_exceptional_cancel(clinic_shift_env):
    env, branches, shift_day = clinic_shift_env
    a1 = branches["a1_doc1"]
    slots = fetch_slots(env, a1, shift_day)

    _, appt_future = book_provisional_visit(
        env, a1, "receptionist_a", slots[0], name="أشرف فكري", phone="+201223334455"
    )
    _, appt_race = book_provisional_visit(
        env, a1, "receptionist_a", slots[1], name="نورهان سامي", phone="+201223334466"
    )
    _, appt_cancel = book_provisional_visit(
        env, a1, "receptionist_a", slots[2], name="خالد نبيل", phone="+201223334477"
    )

    # No-show BEFORE 15-minute grace period is refused (409 grace_period_active).
    early_ns = env.call(
        "POST",
        f"{a1['path']}/appointments/{appt_future['id']}/transition",
        "receptionist_a",
        data={"target_status": "no_show"},
        headers={"If-Match": '"1"'},
    )
    assert early_ns.status_code == 409
    assert early_ns.json()["error"]["code"] == "grace_period_active"

    # Shift appt_race start time to 20 minutes ago (synthetic grace-elapsed fixture).
    past_start = datetime.now(timezone.utc) - timedelta(minutes=20)
    with env.db.writer.begin() as db:
        db.execute(
            text(
                "UPDATE appointments SET starts_at = :s, ends_at = :e, busy_from = :s, busy_until = :b "
                "WHERE id = :aid"
            ),
            {
                "s": past_start,
                "e": past_start + timedelta(minutes=15),
                "b": past_start + timedelta(minutes=20),
                "aid": appt_race["id"],
            },
        )

    # Concurrent race: Desk 1 checks in vs Desk 2 marks no-show -> EXACTLY ONE winner!
    def _act(actor: str, target: str):
        return env.call(
            "POST",
            f"{a1['path']}/appointments/{appt_race['id']}/transition",
            actor,
            data={"target_status": target},
            headers={"If-Match": '"1"'},
            key=f"nsrace-{target}-{uuid4().hex}",
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_ci = pool.submit(_act, "receptionist_a", "checked_in")
        f_ns = pool.submit(_act, "receptionist_a2", "no_show")
        r_ci, r_ns = f_ci.result(), f_ns.result()

    codes = sorted([r_ci.status_code, r_ns.status_code])
    assert codes[0] == 200 and codes[1] in (409, 412), (r_ci.status_code, r_ns.status_code)

    # Exceptional pre-service cancellation requires an explicit reason_code.
    no_reason = env.call(
        "POST",
        f"{a1['path']}/appointments/{appt_cancel['id']}/transition",
        "receptionist_a",
        data={"target_status": "cancelled"},
        headers={"If-Match": '"1"'},
    )
    assert no_reason.status_code == 422

    with_reason = env.call(
        "POST",
        f"{a1['path']}/appointments/{appt_cancel['id']}/transition",
        "receptionist_a",
        data={"target_status": "cancelled", "reason_code": "patient_emergency_left"},
        headers={"If-Match": '"1"'},
    )
    assert with_reason.status_code == 200
    assert with_reason.json()["appointment"]["status"] == "cancelled"
