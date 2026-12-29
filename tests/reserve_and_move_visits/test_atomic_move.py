"""US2 tests: atomic move, competing claim rollback and 100 mid-move fault injections (T07, SC-002)."""

from uuid import uuid4

from sqlalchemy import text

from tests.reserve_and_move_visits.conftest import confirm_terms_from_slot, fetch_slots, terms_from_slot


def _reschedule_payload(branch: dict, target_slot: dict, reason_code: str = "visit_rescheduled") -> dict:
    return {
        **confirm_terms_from_slot(branch, target_slot),
        "target_slot_id": target_slot["id"],
        "reason_code": reason_code,
    }


def test_100_failed_mid_move_injections_preserve_original_price_and_history_then_clean_move_links_one_successor(booking_env):
    env, (alpha, _), day1, _ = booking_env
    slots = fetch_slots(env, alpha, day1)
    orig_slot, target_slot = slots[0], slots[1]

    created = env.call("POST", alpha["path"] + "/appointments", "patient_a",
                       data=terms_from_slot(alpha, orig_slot, source="online"))
    assert created.status_code == 201, created.text
    orig = created.json()["receipt"]
    orig_id = orig["id"]

    # Reject identical target slot (422) and stale revision (412).
    identical = env.call(
        "POST", f"{alpha['path']}/appointments/{orig_id}/reschedule", "patient_a",
        data=_reschedule_payload(alpha, orig_slot), headers={"If-Match": '"1"'},
    )
    assert identical.status_code == 422

    stale = env.call(
        "POST", f"{alpha['path']}/appointments/{orig_id}/reschedule", "patient_a",
        data=_reschedule_payload(alpha, target_slot), headers={"If-Match": '"9"'},
    )
    assert stale.status_code == 412

    # Inject mid-transaction failure between retiring original and inserting successor 100 times (T07 / SC-002).
    def crash_mid_move(stage: str, _meta: dict):
        if stage == "after_retire_before_successor":
            raise RuntimeError("Injected mid-move crash before successor insert")

    env.app.state.booking_authority.fault_injector = crash_mid_move
    try:
        for idx in range(100):
            failed = env.call(
                "POST", f"{alpha['path']}/appointments/{orig_id}/reschedule", "patient_a",
                data=_reschedule_payload(alpha, target_slot),
                headers={"If-Match": '"1"'},
                key=f"fault-move-{idx}",
            )
            assert failed.status_code == 503
    finally:
        env.app.state.booking_authority.fault_injector = None

    # Original must remain confirmed at version 1, original price, exact 1 history row, 0 orphan successors!
    after_faults = env.call("GET", f"/visits/{orig_id}", "patient_a")
    assert after_faults.status_code == 200
    snap = after_faults.json()
    assert snap["status"] == "confirmed"
    assert snap["version"] == 1
    assert snap["amount_minor"] == orig["amount_minor"]
    assert snap["pricing_id"] == orig["pricing_id"]
    assert len(snap["history"]) == 1
    with env.db.writer.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM appointments")) == 1
        assert db.scalar(text("SELECT count(*) FROM appointment_history")) == 1

    # Now perform clean atomic move -> original becomes rescheduled, exactly one successor confirmed.
    move_key = "clean-move-" + uuid4().hex
    moved = env.call(
        "POST", f"{alpha['path']}/appointments/{orig_id}/reschedule", "patient_a",
        data=_reschedule_payload(alpha, target_slot),
        headers={"If-Match": '"1"'},
        key=move_key,
    )
    assert moved.status_code == 200, moved.text
    successor = moved.json()["receipt"]
    assert successor["status"] == "confirmed"
    assert successor["previous_id"] == orig_id
    assert successor["slot_id"] == target_slot["id"]
    assert successor["id"] != orig_id

    # Original is marked rescheduled with successor_id and no edit actions.
    retired = env.call("GET", f"/visits/{orig_id}", "patient_a").json()
    assert retired["status"] == "rescheduled"
    assert retired["successor_id"] == successor["id"]
    assert retired["permitted_actions"] == []
    assert [h["to_status"] for h in retired["history"]] == ["confirmed", "rescheduled"]

    # Original slot is released and bookable again by patient_b!
    rebooked = env.call("POST", alpha["path"] + "/appointments", "patient_b",
                        data=terms_from_slot(alpha, orig_slot, source="online"))
    assert rebooked.status_code == 201, rebooked.text

    # Replaying move returns identical successor receipt without duplicating rows.
    replayed = env.call(
        "POST", f"{alpha['path']}/appointments/{orig_id}/reschedule", "patient_a",
        data=_reschedule_payload(alpha, target_slot),
        headers={"If-Match": '"1"'},
        key=move_key,
    )
    assert replayed.status_code == 200 and replayed.json()["replayed"] is True
    assert replayed.json()["receipt"]["id"] == successor["id"]


def test_competing_claim_on_target_slot_preserves_original_visit(booking_env):
    env, (alpha, _), day1, _ = booking_env
    slots = fetch_slots(env, alpha, day1)
    orig_slot, target_slot = slots[0], slots[1]

    orig = env.call("POST", alpha["path"] + "/appointments", "patient_a",
                    data=terms_from_slot(alpha, orig_slot, source="online")).json()["receipt"]
    # Patient B claims target_slot first!
    competitor = env.call("POST", alpha["path"] + "/appointments", "patient_b",
                          data=terms_from_slot(alpha, target_slot, source="online"))
    assert competitor.status_code == 201

    # Patient A tries to move into contested target_slot -> 409 conflict, original remains confirmed!
    failed = env.call(
        "POST", f"{alpha['path']}/appointments/{orig['id']}/reschedule", "patient_a",
        data=_reschedule_payload(alpha, target_slot),
        headers={"If-Match": '"1"'},
    )
    assert failed.status_code == 409

    preserved = env.call("GET", f"/visits/{orig['id']}", "patient_a").json()
    assert preserved["status"] == "confirmed"
    assert preserved["version"] == 1
    assert preserved["amount_minor"] == orig["amount_minor"]
    assert len(preserved["history"]) == 1
