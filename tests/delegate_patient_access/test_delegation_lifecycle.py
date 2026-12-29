"""Feature 018 (PAT-03) delegation lifecycle, US2/US3, 20 concurrent revocation races, T15 shared phone & FR-007 isolation."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import threading
from uuid import uuid4

from sqlalchemy import text

from tests.delegate_patient_access.conftest import (
    delegated_book_payload,
    delegation_env,  # noqa: F401
    patient_id_for,
    seed_evidence_file,
)
from tests.reserve_and_move_visits.conftest import fetch_slots, terms_from_slot


def _grant_active_delegation(
    env,
    *,
    beneficiary: str = "beneficiary",
    delegate: str = "delegate",
    rights: list[str] | None = None,
    authority: str = "caregiver",
    valid_from: datetime | None = None,
    expires_at: datetime | None = None,
) -> tuple[str, str]:
    now = datetime.now(timezone.utc)
    vf = valid_from or (now - timedelta(minutes=5))
    exp = expires_at or (now + timedelta(days=7))
    ev = seed_evidence_file(env, beneficiary)
    created = env.call("POST", "/me/delegations", beneficiary, data={
        "delegate_user_id": str(env.actors[delegate].id),
        "authority": authority,
        "rights": rights or ["view", "book"],
        "evidence_file_id": ev,
        "valid_from": vf.isoformat(),
        "expires_at": exp.isoformat(),
    })
    assert created.status_code == 201, created.text
    del_id = created.json()["delegation"]["id"]
    dec = env.call(
        "POST",
        f"/admin/delegations/{del_id}/decision",
        "super_admin",
        data={"decision": "approve", "reason_code": "verified_evidence"},
        headers={"If-Match": '"1"'},
    )
    assert dec.status_code == 200, dec.text
    return del_id, patient_id_for(env, beneficiary)


def test_upload_alone_grants_nothing_and_self_approval_denied(delegation_env):
    env, branches, day1, _day2 = delegation_env
    ben_pid = patient_id_for(env, "beneficiary")

    # Quarantined evidence file is rejected
    quarantined_file = seed_evidence_file(env, "beneficiary", scan_state="quarantine")
    now = datetime.now(timezone.utc)
    bad_req = env.call("POST", "/me/delegations", "beneficiary", data={
        "delegate_user_id": str(env.actors["delegate"].id),
        "authority": "parent_guardian",
        "rights": ["view", "book"],
        "evidence_file_id": quarantined_file,
        "valid_from": (now - timedelta(minutes=5)).isoformat(),
        "expires_at": (now + timedelta(days=10)).isoformat(),
    })
    assert bad_req.status_code == 422

    # Accepted evidence creates pending_review ONLY
    ev = seed_evidence_file(env, "beneficiary", scan_state="accepted")
    idem_key = f"del-req-{uuid4().hex}"
    req_body = {
        "delegate_user_id": str(env.actors["delegate"].id),
        "authority": "parent_guardian",
        "rights": ["view", "book"],
        "evidence_file_id": ev,
        "valid_from": (now - timedelta(minutes=5)).isoformat(),
        "expires_at": (now + timedelta(days=10)).isoformat(),
    }
    created = env.call("POST", "/me/delegations", "beneficiary", key=idem_key, data=req_body)
    assert created.status_code == 201, created.text
    delegation = created.json()["delegation"]
    assert delegation["status"] == "pending_review"
    assert delegation["can_book_now"] is False
    assert delegation["permitted_actions"] == []
    del_id = delegation["id"]

    # Idempotent replay returns 200; mismatched body with same key returns 409
    replay = env.call("POST", "/me/delegations", "beneficiary", key=idem_key, data=req_body)
    assert replay.status_code == 200
    assert replay.json()["delegation"]["id"] == del_id
    mismatch = env.call("POST", "/me/delegations", "beneficiary", key=idem_key, data={
        **req_body, "authority": "caregiver",
    })
    assert mismatch.status_code == 409

    # Pending review grants ZERO booking or read rights!
    slot = fetch_slots(env, branches[0], day1)[0]
    pending_book = env.call(
        "POST",
        branches[0]["path"] + "/delegated-appointments",
        "delegate",
        data=delegated_book_payload(branches[0], slot, delegation_id=del_id, beneficiary_patient_id=ben_pid),
    )
    assert pending_book.status_code == 404
    assert env.call("GET", f"/me/delegations/{del_id}/appointments", "delegate").status_code == 404

    # Self-approval / non-platform approval denied (beneficiary & delegate both get 403)
    for actor in ("beneficiary", "delegate"):
        denied = env.call(
            "POST",
            f"/admin/delegations/{del_id}/decision",
            actor,
            data={"decision": "approve", "reason_code": "self_approve"},
            headers={"If-Match": '"1"'},
        )
        assert denied.status_code == 403

    # Stale If-Match rejected with 412
    stale = env.call(
        "POST",
        f"/admin/delegations/{del_id}/decision",
        "super_admin",
        data={"decision": "approve", "reason_code": "verified"},
        headers={"If-Match": '"99"'},
    )
    assert stale.status_code == 412

    # Independent reviewer approves -> becomes active
    approved = env.call(
        "POST",
        f"/admin/delegations/{del_id}/decision",
        "super_admin",
        data={"decision": "approve", "reason_code": "verified_id"},
        headers={"If-Match": '"1"'},
    )
    assert approved.status_code == 200
    assert approved.json()["delegation"]["status"] == "active"

    # Overlapping second active grant for same pair is rejected with 409
    ev2 = seed_evidence_file(env, "beneficiary", scan_state="accepted")
    overlap = env.call("POST", "/me/delegations", "beneficiary", data={
        "delegate_user_id": str(env.actors["delegate"].id),
        "authority": "caregiver",
        "rights": ["view", "book"],
        "evidence_file_id": ev2,
        "valid_from": (now - timedelta(minutes=2)).isoformat(),
        "expires_at": (now + timedelta(days=5)).isoformat(),
    })
    assert overlap.status_code == 409


def test_us2_delegated_booking_visibility_and_booking_only_cancel_denied(delegation_env):
    env, branches, day1, _day2 = delegation_env
    del_id, ben_pid = _grant_active_delegation(env, rights=["view", "book"])

    # GET /me/delegations clearly distinguishes acting_user and beneficiary
    listed = env.call("GET", "/me/delegations", "delegate")
    assert listed.status_code == 200
    body = listed.json()
    assert body["acting_user"]["display_name"] == "عمر حسن"
    assert len(body["received"]) == 1
    assert body["received"][0]["beneficiary_name"] == "ندى حسن"
    assert body["received"][0]["can_book_now"] is True
    assert set(body["received"][0]["permitted_actions"]) == {"view", "book"}

    slot = fetch_slots(env, branches[0], day1)[0]
    # Live terms mismatch returns 409 terms_changed with current_terms
    bad_terms = env.call(
        "POST",
        branches[0]["path"] + "/delegated-appointments",
        "delegate",
        data={
            **delegated_book_payload(branches[0], slot, delegation_id=del_id, beneficiary_patient_id=ben_pid),
            "expected_amount_minor": 999999,
        },
    )
    assert bad_terms.status_code == 409
    assert bad_terms.json()["error"]["code"] == "terms_changed"
    assert bad_terms.json()["current_terms"]["amount_minor"] == slot["amount_minor"]

    # Valid delegated booking commits through Feature 009 invariants
    booked = env.call(
        "POST",
        branches[0]["path"] + "/delegated-appointments",
        "delegate",
        data=delegated_book_payload(branches[0], slot, delegation_id=del_id, beneficiary_patient_id=ben_pid),
    )
    assert booked.status_code == 201, booked.text
    resp = booked.json()
    assert resp["acting_user"]["display_name"] == "عمر حسن"
    assert resp["beneficiary_name"] == "ندى حسن"
    assert resp["permitted_actions"] == []  # booking-only grant has no reschedule/cancel on the visit
    receipt = resp["receipt"]
    assert receipt["patient_id"] == ben_pid
    assert receipt["status"] == "confirmed"
    appt_id = receipt["id"]

    # Verify canonical DB attribution: patient_id = beneficiary, actor_id = delegate
    with env.db.writer.connect() as db:
        p_id, a_id = db.execute(
            text("SELECT patient_id, actor_id FROM appointments WHERE id = :id"),
            {"id": appt_id},
        ).one()
        assert str(p_id) == ben_pid
        assert a_id == env.actors["delegate"].id

    # Booking-only grant is DENIED cancel (403)
    denied_cancel = env.call(
        "POST",
        f"/me/delegations/{del_id}/appointments/{appt_id}/cancel",
        "delegate",
        data={"reason_code": "delegated_cancel"},
        headers={"If-Match": '"1"'},
    )
    assert denied_cancel.status_code == 403

    # Beneficiary sees the confirmed visit intact in GET /me/appointments
    ben_visits = env.call("GET", "/me/appointments?bucket=upcoming", "beneficiary")
    assert ben_visits.status_code == 200
    assert [v["id"] for v in ben_visits.json()["items"]] == [appt_id]
    assert ben_visits.json()["items"][0]["status"] == "confirmed"


def test_us3_twenty_concurrent_revocation_races_zero_post_withdrawal_access(delegation_env):
    """SC-002: Across 20 concurrent revocation races, zero reads or changes succeed after withdrawal."""
    env, branches, day1, _day2 = delegation_env
    slots = fetch_slots(env, branches[0], day1)
    assert len(slots) >= 22, f"Expected >=22 slots, got {len(slots)}"

    # Seed one pre-existing beneficiary visit so reads also verify beneficiary's visit stays intact & hidden after revoke.
    seed_slot = slots[0]
    seed_booked = env.call("POST", branches[0]["path"] + "/appointments", "beneficiary", data={
        **terms_from_slot(branches[0], seed_slot), "slot_id": seed_slot["id"], "source": "online",
    })
    assert seed_booked.status_code == 201, seed_booked.text
    beneficiary_visit_id = seed_booked.json()["receipt"]["id"]

    now = datetime.now(timezone.utc)
    for round_idx in range(20):
        slot = slots[round_idx + 1]
        del_id, ben_pid = _grant_active_delegation(
            env,
            rights=["view", "book", "cancel"],
            valid_from=now - timedelta(minutes=30) + timedelta(seconds=round_idx),
            expires_at=now + timedelta(days=5),
        )

        barrier = threading.Barrier(3)

        def do_revoke():
            barrier.wait()
            return env.call("DELETE", f"/me/delegations/{del_id}", "beneficiary")

        def do_book():
            barrier.wait()
            return env.call(
                "POST",
                branches[0]["path"] + "/delegated-appointments",
                "delegate",
                data=delegated_book_payload(branches[0], slot, delegation_id=del_id, beneficiary_patient_id=ben_pid),
            )

        def do_read():
            barrier.wait()
            return env.call("GET", f"/me/delegations/{del_id}/appointments/{beneficiary_visit_id}", "delegate")

        with ThreadPoolExecutor(max_workers=3) as pool:
            f_rev = pool.submit(do_revoke)
            f_book = pool.submit(do_book)
            f_read = pool.submit(do_read)
            r_rev = f_rev.result()
            r_book = f_book.result()
            r_read = f_read.result()

        assert r_rev.status_code == 204
        assert r_book.status_code in (201, 404), f"Round {round_idx}: unexpected book status {r_book.status_code}: {r_book.text}"
        assert r_read.status_code in (200, 404), f"Round {round_idx}: unexpected read status {r_read.status_code}: {r_read.text}"

        # AFTER withdrawal commits, EVERY subsequent confirm, read list, read single, and cancel MUST fail immediately (404)
        after_list = env.call("GET", f"/me/delegations/{del_id}/appointments", "delegate")
        assert after_list.status_code == 404
        assert "ندى حسن" not in after_list.text
        assert beneficiary_visit_id not in after_list.text

        after_read = env.call("GET", f"/me/delegations/{del_id}/appointments/{beneficiary_visit_id}", "delegate")
        assert after_read.status_code == 404
        assert beneficiary_visit_id not in after_read.text

        after_cancel = env.call(
            "POST",
            f"/me/delegations/{del_id}/appointments/{beneficiary_visit_id}/cancel",
            "delegate",
            data={"reason_code": "delegated_cancel"},
            headers={"If-Match": '"1"'},
        )
        assert after_cancel.status_code == 404

        after_book = env.call(
            "POST",
            branches[0]["path"] + "/delegated-appointments",
            "delegate",
            data=delegated_book_payload(branches[0], slots[-1], delegation_id=del_id, beneficiary_patient_id=ben_pid),
        )
        assert after_book.status_code == 404

    # Beneficiary's original visit and receipt remain completely unchanged!
    ben_check = env.call("GET", "/me/appointments?bucket=upcoming", "beneficiary")
    assert ben_check.status_code == 200
    matching = [item for item in ben_check.json()["items"] if item["id"] == beneficiary_visit_id]
    assert len(matching) == 1
    assert matching[0]["status"] == "confirmed"
    assert matching[0]["version"] == 1


def test_t15_shared_phone_grants_zero_implicit_access_and_no_inherited_privacy_or_visits(delegation_env):
    """T15 & FR-007: Shared phone grants zero implicit access; active delegate cannot access beneficiary's privacy export/visits."""
    env, branches, day1, _day2 = delegation_env
    ben_pid = patient_id_for(env, "beneficiary")

    # Beneficiary books an appointment and submits a privacy export request
    slot = fetch_slots(env, branches[0], day1)[0]
    booked = env.call("POST", branches[0]["path"] + "/appointments", "beneficiary", data={
        **terms_from_slot(branches[0], slot), "slot_id": slot["id"], "source": "online",
    })
    assert booked.status_code == 201
    appt_id = booked.json()["receipt"]["id"]

    pr = env.call("POST", "/me/privacy-requests", "beneficiary", data={
        "kind": "export", "note": "self_export",
    })
    assert pr.status_code == 202, pr.text
    pr_id = pr.json()["privacy_request"]["id"]
    pr_ready = env.call(
        "POST",
        f"/admin/privacy/{pr_id}/decision",
        "super_admin",
        data={"decision": "approve", "reason": "Approved export"},
    )
    assert pr_ready.status_code == 200
    export_file_id = pr_ready.json()["privacy_request"]["result_file_id"]

    # Two unrelated people share phone +201009998877 -> zero implicit access!
    shared_visits = env.call("GET", "/me/appointments?bucket=all", "unrelated_shared_phone")
    assert shared_visits.status_code == 200
    assert shared_visits.json()["items"] == []
    assert env.call("GET", f"/visits/{appt_id}", "unrelated_shared_phone").status_code == 404
    assert env.call("GET", f"/me/privacy-requests/{pr_id}", "unrelated_shared_phone").status_code == 404
    assert env.call("GET", f"/files/{export_file_id}", "unrelated_shared_phone").status_code == 404

    # Even with an ACTIVE full-rights delegation, delegate CANNOT read beneficiary's privacy export,
    # direct /visits/{id}, or direct /me/appointments!
    del_id, _ = _grant_active_delegation(env, rights=["view", "book", "reschedule", "cancel"])

    assert env.call("GET", f"/me/privacy-requests/{pr_id}", "delegate").status_code == 404
    assert env.call("GET", f"/files/{export_file_id}", "delegate").status_code == 404
    assert env.call("GET", f"/visits/{appt_id}", "delegate").status_code == 404
    del_own_visits = env.call("GET", "/me/appointments?bucket=all", "delegate")
    assert del_own_visits.status_code == 200
    assert del_own_visits.json()["items"] == []

    # Delegate CAN read through explicit delegation scope, and CAN cancel with 'cancel' right + If-Match
    scoped_read = env.call("GET", f"/me/delegations/{del_id}/appointments/{appt_id}", "delegate")
    assert scoped_read.status_code == 200
    assert scoped_read.json()["beneficiary_name"] == "ندى حسن"
    assert "cancel" in scoped_read.json()["permitted_actions"]

    # Expired delegation is immediately denied (404)
    with env.db.writer.begin() as db:
        db.execute(
            text("UPDATE patient_delegations SET expires_at = clock_timestamp() - interval '1 second' WHERE id = :id"),
            {"id": del_id},
        )
    assert env.call("GET", f"/me/delegations/{del_id}/appointments", "delegate").status_code == 404
    assert env.call("GET", f"/me/delegations/{del_id}/appointments/{appt_id}", "delegate").status_code == 404
    assert env.call(
        "POST",
        f"/me/delegations/{del_id}/appointments/{appt_id}/cancel",
        "delegate",
        data={"reason_code": "delegated_cancel"},
        headers={"If-Match": '"1"'},
    ).status_code == 404
