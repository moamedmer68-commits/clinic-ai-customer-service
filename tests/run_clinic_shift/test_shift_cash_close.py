"""US3: Idempotent cash collection, side-effect-free receipt reprint, bounded refunds,
cash expenses, interim vs final close (35,000 vs 34,500 -> -500 variance),
independent step-up approver, accountant-only projection, and cross-tenant boundaries."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import text

from tests.run_clinic_shift.conftest import book_provisional_visit, fetch_slots, set_session_mfa


def test_us3_cash_idempotency_reprint_refund_and_variance_close(clinic_shift_env):
    env, branches, shift_day = clinic_shift_env
    a1_d1 = branches["a1_doc1"]
    a1_d2 = branches["a1_doc2"]
    a2_d1 = branches["a2_doc1"]
    today_cairo = datetime.now(timezone.utc).astimezone(ZoneInfo("Africa/Cairo")).date()

    slots_d1 = fetch_slots(env, a1_d1, shift_day)
    slots_d2 = fetch_slots(env, a1_d2, shift_day)
    slots_a2 = fetch_slots(env, a2_d1, shift_day)

    _, appt1 = book_provisional_visit(
        env, a1_d1, "receptionist_a", slots_d1[0], name="مريض الكاش 1", phone="+201551112233"
    )
    _, appt2 = book_provisional_visit(
        env, a1_d2, "receptionist_a", slots_d2[0], name="مريض الكاش 2", phone="+201551112244"
    )
    _, appt3 = book_provisional_visit(
        env, a1_d1, "receptionist_a", slots_d1[1], name="مريض الاسترداد", phone="+201551112255"
    )

    # Accountant sees financial projection ONLY (denied patient directory & agenda reads -> 403).
    assert env.call("GET", a1_d1["path"] + "/patients", "accountant_a").status_code == 403
    assert env.call("GET", a1_d1["path"] + "/appointments", "accountant_a").status_code == 403
    assert env.call("GET", a1_d1["path"] + "/invoices", "accountant_a").status_code == 200

    # Issue invoices: 20,000 + 15,000 = 35,000 EGP minor units (plus 20,000 for refund test).
    inv1 = env.call(
        "POST", a1_d1["path"] + "/invoices", "receptionist_a",
        data={"appointment_id": appt1["id"], "amount_minor": 20000, "currency": "EGP"},
    )
    assert inv1.status_code == 201, inv1.text
    inv1_id = inv1.json()["invoice"]["id"]

    inv2 = env.call(
        "POST", a1_d1["path"] + "/invoices", "receptionist_a",
        data={"appointment_id": appt2["id"], "amount_minor": 15000, "currency": "EGP"},
    )
    assert inv2.status_code == 201, inv2.text
    inv2_id = inv2.json()["invoice"]["id"]

    # Collect cash for inv1 (20,000 minor) and RETRY with same Idempotency-Key -> EXACT same single receipt!
    cash1 = env.call(
        "POST", a1_d1["path"] + "/cash", "receptionist_a",
        data={
            "invoice_id": inv1_id,
            "amount_minor": 20000,
            "currency": "EGP",
            "collector_reference": "CASH-DESK-001",
        },
        key="cash-collect-retry-key",
    )
    assert cash1.status_code == 201, cash1.text
    pay1 = cash1.json()["receipt"]
    assert pay1["receipt_no"].startswith("RCP-")
    assert pay1["settlement_channel"] == "branch_cash_drawer"

    cash1_retry = env.call(
        "POST", a1_d1["path"] + "/cash", "receptionist_a",
        data={
            "invoice_id": inv1_id,
            "amount_minor": 20000,
            "currency": "EGP",
            "collector_reference": "CASH-DESK-001",
        },
        key="cash-collect-retry-key",
    )
    assert cash1_retry.status_code == 200, cash1_retry.text
    assert cash1_retry.json()["replayed"] is True
    assert cash1_retry.json()["receipt"]["id"] == pay1["id"]
    assert cash1_retry.json()["receipt"]["receipt_no"] == pay1["receipt_no"]

    # Reusing the same Idempotency-Key with mismatched amount fails 409!
    mismatch = env.call(
        "POST", a1_d1["path"] + "/cash", "receptionist_a",
        data={
            "invoice_id": inv1_id,
            "amount_minor": 19000,
            "currency": "EGP",
            "collector_reference": "CASH-DESK-001",
        },
        key="cash-collect-retry-key",
    )
    assert mismatch.status_code == 409
    assert mismatch.json()["error"]["code"] == "idempotency_mismatch"

    # Collect cash for inv2 (15,000 minor) -> total captured = 35,000 minor.
    cash2 = env.call(
        "POST", a1_d1["path"] + "/cash", "receptionist_a",
        data={
            "invoice_id": inv2_id,
            "amount_minor": 15000,
            "currency": "EGP",
            "collector_reference": "CASH-DESK-002",
        },
    )
    assert cash2.status_code == 201, cash2.text

    # Reprinting receipt 3 times creates ZERO new financial rows!
    for _ in range(3):
        rep = env.call("GET", f"{a1_d1['path']}/receipts/{pay1['id']}", "receptionist_a")
        assert rep.status_code == 200
        assert rep.json()["receipt_no"] == pay1["receipt_no"]
        assert rep.json()["reprint_side_effects"] is False

    with env.db.writer.begin() as db:
        pay_count = db.scalar(text("SELECT count(*) FROM payments WHERE branch_id = :b"), {"b": a1_d1["branch"]})
    assert pay_count == 2

    # Partial refund + over-refund rejection on a separate invoice (collect 5,000, refund 5,000 -> net 0 so drawer stays 35,000!)
    inv3 = env.call(
        "POST", a1_d1["path"] + "/invoices", "receptionist_a",
        data={"appointment_id": appt3["id"], "amount_minor": 5000, "currency": "EGP"},
    )
    assert inv3.status_code == 201
    cash3 = env.call(
        "POST", a1_d1["path"] + "/cash", "receptionist_a",
        data={
            "invoice_id": inv3.json()["invoice"]["id"],
            "amount_minor": 5000,
            "currency": "EGP",
            "collector_reference": "CASH-DESK-003",
        },
    )
    assert cash3.status_code == 201
    pay3_id = cash3.json()["receipt"]["id"]

    ref1 = env.call(
        "POST", f"{a1_d1['path']}/payments/{pay3_id}/refund", "receptionist_a",
        data={"amount_minor": 3000, "reason": "Partial service adjustment"},
    )
    assert ref1.status_code == 201, ref1.text
    assert ref1.json()["receipt"]["refundable_minor"] == 2000

    # Over-refund (3,000 > 2,000 remaining) MUST be rejected!
    over = env.call(
        "POST", f"{a1_d1['path']}/payments/{pay3_id}/refund", "receptionist_a",
        data={"amount_minor": 3000, "reason": "Attempted over-refund"},
    )
    assert over.status_code == 409
    assert over.json()["error"]["code"] == "over_refund"

    # Refund remaining 2,000 -> net cash from inv3 is 0; expected drawer = 40,000 - 5,000 = 35,000!
    ref2 = env.call(
        "POST", f"{a1_d1['path']}/payments/{pay3_id}/refund", "receptionist_a",
        data={"amount_minor": 2000, "reason": "Full remaining cash refund"},
    )
    assert ref2.status_code == 201

    # Interim close snapshot shows exact expected cash = 35,000 EGP minor units.
    interim = env.call("GET", f"{a1_d1['path']}/close?day={today_cairo.isoformat()}&currency=EGP", "accountant_a")
    assert interim.status_code == 200, interim.text
    snap = interim.json()
    assert snap["snapshot_kind"] == "interim"
    assert snap["captured_cash_minor"] == 40000
    assert snap["cash_refunds_minor"] == 5000
    assert snap["cash_expenses_minor"] == 0
    assert snap["expected_minor"] == 35000
    assert snap["reconciliation"] is None

    # Receptionist CANNOT close the drawer (403)!
    rec_close = env.call(
        "POST", a1_d1["path"] + "/close", "receptionist_a",
        data={"local_day": today_cairo.isoformat(), "currency": "EGP", "actual_minor": 35000},
    )
    assert rec_close.status_code == 403

    # Accountant submits close with physical count 34,500 (-500 variance) WITHOUT reason -> 422!
    no_reason = env.call(
        "POST", a1_d1["path"] + "/close", "accountant_a",
        data={"local_day": today_cairo.isoformat(), "currency": "EGP", "actual_minor": 34500},
    )
    assert no_reason.status_code == 422
    assert no_reason.json()["error"]["code"] == "variance_reason_required"

    # Accountant submits close with reason -> status = pending_approval, variance_minor = -500!
    submitted = env.call(
        "POST", a1_d1["path"] + "/close", "accountant_a",
        data={
            "local_day": today_cairo.isoformat(),
            "currency": "EGP",
            "actual_minor": 34500,
            "reason": "Short 5.00 EGP change note verified during drawer count",
        },
    )
    assert submitted.status_code == 201, submitted.text
    rec = submitted.json()["reconciliation"]
    assert rec["status"] == "pending_approval"
    assert rec["expected_minor"] == 35000
    assert rec["actual_minor"] == 34500
    assert rec["variance_minor"] == -500
    assert rec["can_approve"] is False  # closer cannot approve their own variance!

    # Self-approval MUST fail 403 (even with fresh MFA)!
    set_session_mfa(env, "accountant_a", fresh=True)
    self_app = env.call(
        "POST", f"{a1_d1['path']}/close/{rec['id']}/approve", "accountant_a",
        data={"approval_reason": "Trying to approve my own shortage"},
        headers={"If-Match": '"1"'},
    )
    assert self_app.status_code == 403
    assert self_app.json()["error"]["code"] == "self_approval_forbidden"

    # Different manager WITHOUT fresh MFA fails 403 mfa_required!
    set_session_mfa(env, "manager_a", fresh=False)
    no_mfa = env.call(
        "POST", f"{a1_d1['path']}/close/{rec['id']}/approve", "manager_a",
        data={"approval_reason": "Reviewed shortage log"},
        headers={"If-Match": '"1"'},
    )
    assert no_mfa.status_code == 403
    assert no_mfa.json()["error"]["code"] == "mfa_required"

    # Different manager WITH fresh MFA approves -> locked closed!
    set_session_mfa(env, "manager_a", fresh=True)
    approved = env.call(
        "POST", f"{a1_d1['path']}/close/{rec['id']}/approve", "manager_a",
        data={"approval_reason": "Verified count sheet and signed shortage"},
        headers={"If-Match": '"1"'},
    )
    assert approved.status_code == 200, approved.text
    final_rec = approved.json()["reconciliation"]
    assert final_rec["status"] == "closed"
    assert final_rec["locked"] is True
    assert final_rec["approved_by"] != final_rec["closed_by"]

    # Post-close lock prevents new cash collections or second close on the closed day!
    _, appt_late = book_provisional_visit(
        env, a1_d1, "receptionist_a", slots_d1[2], name="مريض بعد الإغلاق", phone="+201551112299"
    )
    inv_late = env.call(
        "POST", a1_d1["path"] + "/invoices", "receptionist_a",
        data={"appointment_id": appt_late["id"], "amount_minor": 10000, "currency": "EGP"},
    )
    assert inv_late.status_code == 201
    late_cash = env.call(
        "POST", a1_d1["path"] + "/cash", "receptionist_a",
        data={
            "invoice_id": inv_late.json()["invoice"]["id"],
            "amount_minor": 10000,
            "currency": "EGP",
            "collector_reference": "CASH-AFTER-CLOSE",
        },
    )
    assert late_cash.status_code == 409
    assert late_cash.json()["error"]["code"] == "drawer_closed"

    # Balanced close with posted cash expense on Branch A2 -> locks immediately with zero unexplained minor units!
    _, appt_a2 = book_provisional_visit(
        env, a2_d1, "receptionist_a2_branch", slots_a2[0], name="مريض الزمالك", phone="+201559990001"
    )
    inv_a2 = env.call(
        "POST", a2_d1["path"] + "/invoices", "receptionist_a2_branch",
        data={"appointment_id": appt_a2["id"], "amount_minor": 25000, "currency": "EGP"},
    )
    assert inv_a2.status_code == 201
    assert env.call(
        "POST", a2_d1["path"] + "/cash", "receptionist_a2_branch",
        data={
            "invoice_id": inv_a2.json()["invoice"]["id"],
            "amount_minor": 25000,
            "currency": "EGP",
            "collector_reference": "CASH-A2-001",
        },
    ).status_code == 201
    exp = env.call(
        "POST", a2_d1["path"] + "/expenses", "accountant_a",
        data={
            "local_day": today_cairo.isoformat(),
            "amount_minor": 1500,
            "currency": "EGP",
            "category": "supplies",
            "reason": "Thermal receipt paper rolls",
        },
    )
    assert exp.status_code == 201
    bal_close = env.call(
        "POST", a2_d1["path"] + "/close", "accountant_a",
        data={"local_day": today_cairo.isoformat(), "currency": "EGP", "actual_minor": 23500},
    )
    assert bal_close.status_code == 201, bal_close.text
    assert bal_close.json()["reconciliation"]["status"] == "closed"
    assert bal_close.json()["reconciliation"]["variance_minor"] == 0

    # Cross-tenant & wrong-audience negative boundaries:
    # Tenant B owner cannot inspect Tenant A branch -> indistinguishable 404.
    assert env.call("GET", a1_d1["path"] + "/close", "owner_b").status_code == 404
    assert env.call("GET", a1_d1["path"] + "/patients", "owner_b").status_code == 404
    assert env.call("GET", f"{a1_d1['path']}/receipts/{pay1['id']}", "owner_b").status_code == 404
    # Patient audience receives 403 on staff endpoints.
    assert env.call("GET", a1_d1["path"] + "/appointments", "patient_p").status_code == 403
    assert env.call("GET", a1_d1["path"] + "/close", "patient_p").status_code == 403
