"""Integrated E2E verification across Features 001-012 on PostgreSQL 16 (head 010_run_clinic_shift)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from tests.reserve_and_move_visits.conftest import _seed_patient, fetch_slots, terms_from_slot
from tests.run_clinic_shift.conftest import set_session_mfa


@pytest.fixture
def integrated_011_012_env(monkeypatch, request):
    monkeypatch.setenv("PATIENT_PORTAL_ENABLED", "true")
    monkeypatch.setenv("PRIVACY_RIGHTS_ENABLED", "true")
    env, branches, shift_day = request.getfixturevalue("clinic_shift_env")
    if "patient_a" not in env.actors:
        _seed_patient(env, "patient_a", "أحمد طارق")
    assert env.app.state.patient_portal is not None
    assert env.app.state.privacy_rights is not None
    assert env.app.state.clinic_shift is not None
    return env, branches, shift_day


def test_end_to_end_shift_cash_and_privacy_legal_hold_erasure(integrated_011_012_env):
    env, branches, shift_day = integrated_011_012_env
    a1_d1 = branches["a1_doc1"]
    patient_a_uid = env.actors["patient_a"].id
    today_cairo = datetime.now(timezone.utc).astimezone(ZoneInfo("Africa/Cairo")).date()

    # 1. Live slots (008) -> Patient A books 2 visits (009) -> verified self listing (010).
    slots = fetch_slots(env, a1_d1, shift_day)
    assert len(slots) >= 2
    b1 = env.call("POST", a1_d1["path"] + "/appointments", "patient_a", data=terms_from_slot(a1_d1, slots[0]))
    b2 = env.call("POST", a1_d1["path"] + "/appointments", "patient_a", data=terms_from_slot(a1_d1, slots[1]))
    assert b1.status_code == 201 and b2.status_code == 201
    appt1 = b1.json()["receipt"]
    appt2 = b2.json()["receipt"]

    mine = env.call("GET", "/me/appointments?bucket=upcoming", "patient_a")
    assert mine.status_code == 200 and len(mine.json()["items"]) == 2

    # 2. Clinic shift (012): reception checks in visit 1 -> queue #1; assigned doctor starts & completes.
    ci = env.call(
        "POST",
        f"{a1_d1['path']}/appointments/{appt1['id']}/transition",
        "receptionist_a",
        data={"target_status": "checked_in", "reason_code": "patient_arrived"},
        headers={"If-Match": f'"{appt1["version"]}"'},
    )
    assert ci.status_code == 200, ci.text
    assert ci.json()["appointment"]["queue_entry"]["number"] == 1
    v2 = ci.json()["appointment"]["version"]

    # Receptionist cannot start or complete care (separation of duties).
    assert env.call(
        "POST",
        f"{a1_d1['path']}/appointments/{appt1['id']}/transition",
        "receptionist_a",
        data={"target_status": "in_service", "reason_code": "denied"},
        headers={"If-Match": f'"{v2}"'},
    ).status_code == 403

    started = env.call(
        "POST",
        f"{a1_d1['path']}/appointments/{appt1['id']}/transition",
        "doctor_1",
        data={"target_status": "in_service", "reason_code": "doctor_started"},
        headers={"If-Match": f'"{v2}"'},
    )
    assert started.status_code == 200, started.text
    completed = env.call(
        "POST",
        f"{a1_d1['path']}/appointments/{appt1['id']}/transition",
        "doctor_1",
        data={"target_status": "completed", "reason_code": "doctor_completed"},
        headers={"If-Match": f'"{started.json()["appointment"]["version"]}"'},
    )
    assert completed.status_code == 200, completed.text

    # 3. Cash invoice + cash collection + balanced daily close (012).
    inv = env.call(
        "POST", a1_d1["path"] + "/invoices", "receptionist_a",
        data={"appointment_id": appt1["id"], "amount_minor": 30000, "currency": "EGP"},
    )
    assert inv.status_code == 201, inv.text
    invoice_id = inv.json()["invoice"]["id"]

    cash = env.call(
        "POST", a1_d1["path"] + "/cash", "receptionist_a",
        data={"invoice_id": invoice_id, "amount_minor": 30000, "currency": "EGP", "collector_reference": "INT-011-012-1"},
    )
    assert cash.status_code == 201, cash.text
    close = env.call(
        "POST", a1_d1["path"] + "/close", "accountant_a",
        data={"local_day": today_cairo.isoformat(), "actual_minor": 30000, "currency": "EGP"},
    )
    assert close.status_code == 201, close.text
    assert close.json()["reconciliation"]["status"] == "closed"

    # 4. Privacy rights (011): single-use export (1st 200, 2nd 410) + real invoice hold + erasure preserving visit 2 continuity.
    set_session_mfa(env, "super_admin", fresh=True)
    exp = env.call("POST", "/me/privacy-requests", "patient_a", data={"kind": "export"})
    assert exp.status_code == 202, exp.text
    exp_id = exp.json()["privacy_request"]["id"]
    exp_ok = env.call(
        "POST", f"/admin/privacy/{exp_id}/decision", "super_admin",
        data={"decision": "approve", "reason": "Verified integrated export"},
    )
    assert exp_ok.status_code == 200, exp_ok.text
    file_id = exp_ok.json()["privacy_request"]["result_file_id"]
    dl1 = env.call("GET", f"/files/{file_id}", "patient_a")
    dl2 = env.call("GET", f"/files/{file_id}", "patient_a")
    assert dl1.status_code == 200 and dl2.status_code == 410

    # Place a scoped legal hold on the REAL Feature 012 invoice!
    hold = env.call(
        "POST", "/admin/privacy/holds", "super_admin",
        data={
            "clinic_id": a1_d1["clinic"],
            "subject_user_id": str(patient_a_uid),
            "resource_type": "invoice",
            "resource_id": invoice_id,
            "authority_ref": "TAX-INT-011-012",
            "scope_reason": "Statutory cash invoice preservation",
            "review_at": (datetime.now(timezone.utc) + timedelta(days=90)).isoformat(),
        },
    )
    assert hold.status_code == 201, hold.text

    erase = env.call("POST", "/me/privacy-requests", "patient_a", data={"kind": "erasure"})
    assert erase.status_code == 202, erase.text
    erase_id = erase.json()["privacy_request"]["id"]
    dec = env.call(
        "POST", f"/admin/privacy/{erase_id}/decision", "super_admin",
        data={"decision": "approve", "reason": "Verified erasure with active invoice hold and visit continuity"},
    )
    assert dec.status_code == 200, dec.text
    pr = dec.json()["privacy_request"]
    assert pr["status"] == "partially_completed"
    assert pr["partial_result"]["active_visits_protected"] >= 1
    assert pr["partial_result"]["credentials_revoked"] is True
    assert len(pr["partial_result"]["retained_items"]) == 1
    assert pr["partial_result"]["retained_items"][0]["resource_id"] == invoice_id

    # Patient A's revoked session is rejected immediately (401), while clinic staff still sees visit 2 on the branch shift agenda!
    assert env.call("GET", "/me/appointments?bucket=upcoming", "patient_a").status_code == 401
    agenda = env.call("GET", f"{a1_d1['path']}/appointments?day={shift_day.isoformat()}", "receptionist_a")
    assert agenda.status_code == 200, agenda.text
    assert any(item["id"] == appt2["id"] and item["status"] == "confirmed" for item in agenda.json()["items"])
