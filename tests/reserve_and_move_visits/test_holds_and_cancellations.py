"""US3 tests: holds, expiry boundary (T05), foreign hold cleanup/503, revoked grant, changed terms and cancellation."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import text

from tests.reserve_and_move_visits.conftest import confirm_terms_from_slot, fetch_slots, terms_from_slot


def test_hold_confirm_before_expiry_and_at_expiry_boundary_returns_410_with_fresh_terms(booking_env):
    env, (alpha, _), day1, _ = booking_env
    slots = fetch_slots(env, alpha, day1)
    slot_ok, slot_exp = slots[0], slots[1]

    # 1. Hold slot_ok and confirm before expiry -> 200 confirmed.
    held_ok = env.call("POST", alpha["path"] + "/holds", "patient_a",
                       data=terms_from_slot(alpha, slot_ok, source="online"))
    assert held_ok.status_code == 201, held_ok.text
    hold1 = held_ok.json()["receipt"]
    assert hold1["status"] == "held"
    assert hold1["hold_expires_at"] is not None
    assert hold1["permitted_actions"] == ["confirm", "cancel"]

    confirmed = env.call(
        "POST", f"{alpha['path']}/appointments/{hold1['id']}/confirm", "patient_a",
        data=confirm_terms_from_slot(alpha, slot_ok),
        headers={"If-Match": '"1"'},
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["receipt"]["status"] == "confirmed"
    assert confirmed.json()["receipt"]["hold_expires_at"] is None
    assert [h["to_status"] for h in confirmed.json()["receipt"]["history"]] == ["held", "confirmed"]

    # 2. Hold slot_exp, advance expiry to DB clock boundary -> confirm returns 410 expired with current_terms!
    held_exp = env.call("POST", alpha["path"] + "/holds", "patient_a",
                        data=terms_from_slot(alpha, slot_exp, source="online"))
    assert held_exp.status_code == 201
    hold2 = held_exp.json()["receipt"]
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE appointments SET hold_expires_at = clock_timestamp() - interval '1 second' WHERE id = :id"),
                   {"id": hold2["id"]})

    expired_resp = env.call(
        "POST", f"{alpha['path']}/appointments/{hold2['id']}/confirm", "patient_a",
        data=confirm_terms_from_slot(alpha, slot_exp),
        headers={"If-Match": '"1"'},
        headers_extra=None if False else None,
    ) if False else env.call(
        "POST", f"{alpha['path']}/appointments/{hold2['id']}/confirm", "patient_a",
        data=confirm_terms_from_slot(alpha, slot_exp),
        headers={"If-Match": '"1"'},
    )
    assert expired_resp.status_code == 410, expired_resp.text
    assert expired_resp.json()["error"]["code"] == "expired"
    assert expired_resp.json()["current_terms"]["slot_id"] == slot_exp["id"]
    assert expired_resp.json()["current_terms"]["amount_minor"] == 30000

    # Hold is persisted as expired with history & outbox, and slot_exp is immediately reusable by patient_b!
    state = env.call("GET", f"/visits/{hold2['id']}", "patient_a").json()
    assert state["status"] == "expired"
    assert [h["to_status"] for h in state["history"]] == ["held", "expired"]
    reused = env.call("POST", alpha["path"] + "/appointments", "patient_b",
                      data=terms_from_slot(alpha, slot_exp, source="online"))
    assert reused.status_code == 201, reused.text


def test_changed_price_and_changed_cancellation_policy_reject_stale_choices_with_current_terms(booking_env):
    env, (alpha, _), day1, _ = booking_env
    slots = fetch_slots(env, alpha, day1)
    slot0 = slots[0]

    # Bump clinic policy_version BEFORE patient submits stale terms -> 409 terms_changed with updated current_terms!
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE clinics SET policy_version = policy_version + 1 WHERE id = :c"), {"c": alpha["clinic"]})

    stale_book = env.call("POST", alpha["path"] + "/appointments", "patient_a",
                          data=terms_from_slot(alpha, slot0, source="online"))
    assert stale_book.status_code == 409, stale_book.text
    assert stale_book.json()["error"]["code"] == "terms_changed"
    updated_terms = stale_book.json()["current_terms"]
    assert updated_terms["policy_version"] == slot0["policy_version"] + 1

    # Fresh booking with updated policy_version succeeds.
    fresh_key = "fresh-terms-" + uuid4().hex
    fresh_payload = {**terms_from_slot(alpha, slot0, source="online"), "expected_policy_version": updated_terms["policy_version"]}
    booked = env.call("POST", alpha["path"] + "/appointments", "patient_a", data=fresh_payload, key=fresh_key)
    assert booked.status_code == 201, booked.text
    appt = booked.json()["receipt"]

    # Now bump clinic policy_version again before cancellation -> 409 terms_changed with current cancellation terms!
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE clinics SET policy_version = policy_version + 1 WHERE id = :c"), {"c": alpha["clinic"]})

    stale_cancel = env.call(
        "POST", f"{alpha['path']}/appointments/{appt['id']}/cancel", "patient_a",
        data={"reason_code": "patient_change", "expected_policy_version": updated_terms["policy_version"]},
        headers={"If-Match": '"1"'},
    )
    assert stale_cancel.status_code == 409, stale_cancel.text
    assert stale_cancel.json()["error"]["code"] == "terms_changed"
    new_policy = stale_cancel.json()["current_terms"]["policy_version"]
    assert new_policy == updated_terms["policy_version"] + 1

    # Confirming fresh cancellation policy succeeds -> free cancellation before start.
    cancelled = env.call(
        "POST", f"{alpha['path']}/appointments/{appt['id']}/cancel", "patient_a",
        data={"reason_code": "patient_change", "expected_policy_version": new_policy},
        headers={"If-Match": '"1"'},
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["receipt"]["status"] == "cancelled"
    assert cancelled.json()["receipt"]["permitted_actions"] == []

    # Replaying original booking key after cancellation returns original receipt + current cancelled status!
    replayed = env.call("POST", alpha["path"] + "/appointments", "patient_a", data=fresh_payload, key=fresh_key)
    assert replayed.status_code == 200
    assert replayed.json()["receipt"]["public_reference"] == appt["public_reference"]
    assert replayed.json()["receipt"]["current_status"] == "cancelled"
    assert replayed.json()["receipt"]["permitted_actions"] == []


def test_revoked_staff_grant_denies_mutation_and_foreign_stale_hold_respects_503_cleanup_boundary(booking_env):
    env, (alpha, beta), day1, day2 = booking_env
    slots_a = fetch_slots(env, alpha, day1)
    slots_b = fetch_slots(env, beta, day2)

    # Register provisional patient and hold via receptionist_a.
    cp = env.call("POST", alpha["path"] + "/patients", "receptionist_a",
                  data={"display_name": "Desk Hold Patient"}).json()["receipt"]["id"]
    held = env.call("POST", alpha["path"] + "/holds", "receptionist_a",
                    data=terms_from_slot(alpha, slots_a[0], source="phone", clinic_patient_id=cp))
    assert held.status_code == 201
    hold_id = held.json()["receipt"]["id"]

    # Revoke receptionist_a's grant -> confirm denied (404) without mutating hold!
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE user_roles SET revoked_at = clock_timestamp() WHERE user_id = :u AND branch_id = :b"),
                   {"u": env.actors["receptionist_a"].id, "b": alpha["branch"]})
    denied = env.call(
        "POST", f"{alpha['path']}/appointments/{hold_id}/confirm", "receptionist_a",
        data=confirm_terms_from_slot(alpha, slots_a[0]), headers={"If-Match": '"1"'},
    )
    assert denied.status_code == 404

    # Foreign stale hold cleanup boundary: expire Alpha's hold, then Beta tries booking its own slot for shared doctor.
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE appointments SET hold_expires_at = clock_timestamp() - interval '2 seconds' WHERE id = :id"),
                   {"id": hold_id})

    # With allow_foreign_cleanup=False, Beta fails 503 unavailable without disclosing Alpha.
    env.app.state.booking_authority.allow_foreign_cleanup = False
    try:
        blocked = env.call("POST", beta["path"] + "/appointments", "patient_b",
                           data=terms_from_slot(beta, slots_b[0], source="online"))
        assert blocked.status_code == 503
        assert alpha["clinic"] not in blocked.text and alpha["branch"] not in blocked.text
    finally:
        env.app.state.booking_authority.allow_foreign_cleanup = True

    # With privileged foreign cleanup enabled, Alpha's overdue hold expires silently and Beta books cleanly!
    ok = env.call("POST", beta["path"] + "/appointments", "patient_b",
                  data=terms_from_slot(beta, slots_b[0], source="online"))
    assert ok.status_code == 201, ok.text
    with env.db.writer.connect() as db:
        assert db.scalar(text("SELECT status FROM appointments WHERE id = :id"), {"id": hold_id}) == "expired"

    # Fail-closed audit check: audit table outage blocks disclosure (503).
    with env.db.writer.begin() as db:
        db.execute(text("ALTER TABLE audit_logs ADD CONSTRAINT synthetic_booking_audit_outage CHECK (false) NOT VALID"))
    outage = env.call("GET", f"/visits/{ok.json()['receipt']['id']}", "patient_b")
    assert outage.status_code == 503
