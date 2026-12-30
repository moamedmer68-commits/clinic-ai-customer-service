"""US1, US3 & CLI tests for Feature 024 controlled pilot cohort rehearsal (T25)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from uuid import uuid4

import pytest

from deployment import pilot_scorecard
from tests.run_clinic_shift.conftest import (
    book_provisional_visit,
    clinic_shift_env,  # noqa: F401
    directory_env,  # noqa: F401
    fetch_slots,
    identity_postgres,  # noqa: F401
    migrate,
    terms_from_slot,
)
from tests.validate_pilot.test_scorecard import sample


def test_us1_two_branches_shared_doctor_bilingual_booking_cash_support_and_isolation(monkeypatch, request):
    monkeypatch.setenv("SUPPORT_GOVERNANCE_ENABLED", "true")
    monkeypatch.delenv("AI_RECEPTIONIST_ENABLED", raising=False)
    env, branches, shift_day = request.getfixturevalue("clinic_shift_env")
    migrate(env.db, "upgrade", "011_govern_support_cases")

    # Optional AI assistance is OFF during controlled pilot.
    assert env.app.state.graph is None
    assert env.app.state.support_governance is not None

    a1_doc1 = branches["a1_doc1"]
    a2_doc1 = branches["a2_doc1"]
    b1_doc1 = branches["b1_doc1"]
    assert a1_doc1["doctor_id"] == a2_doc1["doctor_id"] == b1_doc1["doctor_id"]
    assert a1_doc1["clinic"] == a2_doc1["clinic"] != b1_doc1["clinic"]

    # 1. Manual Arabic (ar-EG) booking on Branch A1 + cash collection at the clinic.
    slot_a1 = fetch_slots(env, a1_doc1, shift_day)[0]
    book_ar = env.call(
        "POST",
        a1_doc1["path"] + "/appointments",
        "patient_p",
        data=terms_from_slot(a1_doc1, slot_a1),
        locale="ar-EG",
        key=f"pilot-ar-{uuid4().hex}",
    )
    assert book_ar.status_code == 201, book_ar.text
    appt_ar = book_ar.json()["receipt"]

    inv_ar = env.call(
        "POST",
        a1_doc1["path"] + "/invoices",
        "receptionist_a",
        data={"appointment_id": appt_ar["id"], "amount_minor": 20000, "currency": "EGP"},
        locale="ar-EG",
    )
    assert inv_ar.status_code == 201, inv_ar.text
    cash_ar = env.call(
        "POST",
        a1_doc1["path"] + "/cash",
        "receptionist_a",
        data={
            "invoice_id": inv_ar.json()["invoice"]["id"],
            "amount_minor": 20000,
            "currency": "EGP",
            "collector_reference": "PILOT-CASH-A1",
        },
        locale="ar-EG",
        key=f"pilot-cash-{uuid4().hex}",
    )
    assert cash_ar.status_code == 201, cash_ar.text

    # 2. Manual English (en-EG) booking on Branch A2 for the same shared doctor.
    slot_a2 = fetch_slots(env, a2_doc1, shift_day)[0]
    _, appt_en = book_provisional_visit(
        env, a2_doc1, "receptionist_a2_branch", slot_a2, name="Pilot English Patient", phone="+201559990011"
    )
    assert appt_en["status"] == "confirmed"

    # 3. Shared doctor also serves Clinic B; Clinic B owner cannot access Clinic A's visits or cash.
    slot_b1 = fetch_slots(env, b1_doc1, shift_day)[0]
    assert slot_b1["doctor_id"] == a1_doc1["doctor_id"]
    assert env.call("GET", a1_doc1["path"] + "/invoices", "owner_b").status_code in (403, 404)
    assert env.call("GET", a1_doc1["path"] + "/appointments", "owner_b").status_code in (403, 404)
    assert env.call("GET", a2_doc1["path"] + "/appointments", "receptionist_a").status_code in (403, 404)

    # 4. Bilingual support case intake while assistant is offline:
    #    unconfigured branch fails closed (503) until a named fallback owner is registered.
    cfg_res = env.call(
        "PUT",
        a1_doc1["path"] + "/support-routing",
        "founder",
        data={
            "default_owner_id": str(env.actors["receptionist_a"].id),
            "shift_manager_id": str(env.actors["manager_a"].id),
            "fallback_contact_ar": "اتصل مباشرة باستقبال فرع النيل على +20227351111",
            "fallback_contact_en": "Call Nile Branch reception directly at +20227351111",
            "urgent_sla_minutes": 15,
            "routine_sla_minutes": 480,
        },
    )
    assert cfg_res.status_code == 200, cfg_res.text

    case_res = env.call(
        "POST",
        "/support/cases",
        "patient_p",
        data={
            "clinic_id": a1_doc1["clinic"],
            "branch_id": a1_doc1["branch"],
            "kind": "booking_issue",
            "priority": "routine",
            "summary": "Pilot cohort rehearsal check-in question",
            "locale": "ar-EG",
        },
        locale="ar-EG",
        key=f"pilot-case-{uuid4().hex}",
    )
    assert case_res.status_code == 201, case_res.text
    assert case_res.json()["case"]["public_reference"].startswith("HD-")

    # 5. Simulated incident freeze halts new expansion while preserving existing confirmed visit.
    frozen = pilot_scorecard.assess(sample(7, 50).model_copy(update={"incidents": ["isolation"]}))
    assert frozen["status"] == "stop"
    assert frozen["freeze_new_exposure"] is True
    assert frozen["reopen_requires_reconciliation"] is True
    assert frozen["approval_to_expand"] is False

    existing = env.call("GET", f"/visits/{appt_ar['id']}", "patient_p", locale="ar-EG")
    assert existing.status_code == 200, existing.text
    assert existing.json()["status"] == "confirmed"


def test_pilot_scorecard_cli_writes_evidence_and_blocks_overwrite(monkeypatch, tmp_path: Path):
    wave_path = tmp_path / "wave.json"
    evidence_path = tmp_path / "evidence.json"
    wave_path.write_text(sample(7, 50).model_dump_json(), encoding="utf-8")

    monkeypatch.setattr(
        sys, "argv", ["pilot_scorecard", "--wave", str(wave_path), "--evidence", str(evidence_path)]
    )
    assert pilot_scorecard.main() == 0
    written = json.loads(evidence_path.read_text(encoding="utf-8"))
    assert written["status"] == "eligible_for_owner_review"
    assert written["owner_signoff"] == "OPEN"
    assert written["approval_to_expand"] is False

    # Refuses overwriting an existing evidence file.
    with pytest.raises(SystemExit) as exc:
        pilot_scorecard.main()
    assert exc.value.code == 2

    # Stop wave exits non-zero (1) and sets freeze flags.
    stop_wave = tmp_path / "stop-wave.json"
    stop_evidence = tmp_path / "stop-evidence.json"
    stop_wave.write_text(
        sample(7, 50).model_copy(update={"incidents": ["overlap"]}).model_dump_json(), encoding="utf-8"
    )
    monkeypatch.setattr(
        sys, "argv", ["pilot_scorecard", "--wave", str(stop_wave), "--evidence", str(stop_evidence)]
    )
    assert pilot_scorecard.main() == 1
    stopped = json.loads(stop_evidence.read_text(encoding="utf-8"))
    assert stopped["status"] == "stop" and stopped["freeze_new_exposure"] is True
