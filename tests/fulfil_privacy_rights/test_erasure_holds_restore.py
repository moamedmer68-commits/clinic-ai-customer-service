"""US3, T15 & T17 tests: erasure with active visit + partial legal hold, backup restore tombstone replay, hold release, retention overlap & negative permissions."""

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from sqlalchemy import text

from clinic_platform.identity.crypto import token_digest
from tests.fulfil_privacy_rights.conftest import fetch_slots, terms_from_slot


def test_us3_erasure_active_visit_partial_hold_restore_replay_and_hold_release(privacy_env):
    env, branches, day1, _ = privacy_env
    branch_a = branches[0]
    svc = env.app.state.privacy_rights
    patient_a_uid = env.actors["patient_a"].id

    with env.db.writer.connect() as db:
        patient_a_pid = UUID(str(db.scalar(
            text("SELECT id FROM patients WHERE user_id = :u"),
            {"u": patient_a_uid},
        )))

    # 1. Seed Patient A state:
    #    - Active confirmed visit (care MUST continue through clinic staff after erasure)
    #    - Granted reminders consent (MUST be withdrawn on erasure and stay disabled despite hold)
    #    - An export archive + a patient attachment file (MUST be purged & tombstoned)
    #    - A scoped legal hold on a synthetic invoice ONLY (MUST stay restricted & explained)
    slots = fetch_slots(env, branch_a, day1)
    booked = env.call("POST", branch_a["path"] + "/appointments", "patient_a", data=terms_from_slot(branch_a, slots[0]))
    assert booked.status_code == 201, booked.text
    active_appt_id = booked.json()["receipt"]["id"]

    env.call(
        "POST",
        "/me/consents",
        "patient_a",
        data={"purpose": "reminders", "decision": "granted", "policy_version": "2026-12-v1"},
    )
    assert svc.check_send_permitted(patient_a_pid, "reminders")["permitted"] is True

    # Create & approve an export archive so Patient A has a live export file before erasure.
    exp_req = env.call("POST", "/me/privacy-requests", "patient_a", data={"kind": "export"})
    assert exp_req.status_code == 202
    exp_id = exp_req.json()["privacy_request"]["id"]
    exp_dec = env.call(
        "POST",
        f"/admin/privacy/{exp_id}/decision",
        "super_admin",
        data={"decision": "approve", "reason": "Pre-erasure export"},
    )
    assert exp_dec.status_code == 200
    old_export_file_id = exp_dec.json()["privacy_request"]["result_file_id"]

    # Seed a patient attachment file in files table.
    old_attachment_key = f"privacy-attachments/{patient_a_uid}/lab-scan.pdf"
    with env.db.writer.begin() as db:
        old_attachment_id = str(db.scalar(text("""
            INSERT INTO files (owner_id, clinic_id, object_key, purpose, mime, bytes, digest, scan_state)
            VALUES (:u, :c, :k, 'privacy_attachment', 'application/pdf', 4096, :d, 'accepted')
            RETURNING id
        """), {"u": patient_a_uid, "c": branch_a["clinic"], "k": old_attachment_key, "d": token_digest(old_attachment_key)}))

    # Create a scoped legal hold on an INVOICE only (mandatory future review_at).
    invoice_id = str(uuid4())
    past_hold = env.call(
        "POST",
        "/admin/privacy/holds",
        "super_admin",
        data={
            "clinic_id": branch_a["clinic"],
            "subject_user_id": str(patient_a_uid),
            "resource_type": "invoice",
            "resource_id": invoice_id,
            "authority_ref": "TAX-EG-2026-001",
            "scope_reason": "Statutory tax invoice preservation",
            "review_at": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
        },
    )
    assert past_hold.status_code == 422  # Past review_at rejected (FR-007).

    hold_res = env.call(
        "POST",
        "/admin/privacy/holds",
        "super_admin",
        data={
            "clinic_id": branch_a["clinic"],
            "subject_user_id": str(patient_a_uid),
            "resource_type": "invoice",
            "resource_id": invoice_id,
            "authority_ref": "TAX-EG-2026-001",
            "scope_reason": "Statutory 5-year tax invoice preservation",
            "review_at": (datetime.now(timezone.utc) + timedelta(days=90)).isoformat(),
        },
    )
    assert hold_res.status_code == 201, hold_res.text
    hold_id = hold_res.json()["legal_hold"]["id"]

    # 2. Patient A submits an erasure request.
    erasure_req = env.call(
        "POST",
        "/me/privacy-requests",
        "patient_a",
        data={"kind": "erasure", "note": "Please erase my personal data"},
    )
    assert erasure_req.status_code == 202, erasure_req.text
    erasure_id = erasure_req.json()["privacy_request"]["id"]

    # Negative authority checks: non-reviewer (receptionist / patient_b) -> 403; stale MFA -> 403 mfa_required.
    assert env.call(
        "POST",
        f"/admin/privacy/{erasure_id}/decision",
        "receptionist_a",
        data={"decision": "approve", "reason": "Unauthorized staff attempt"},
    ).status_code == 403
    assert env.call(
        "POST",
        f"/admin/privacy/{erasure_id}/decision",
        "patient_b",
        data={"decision": "approve", "reason": "Unauthorized patient attempt"},
    ).status_code == 403

    with env.db.writer.begin() as db:
        db.execute(
            text("UPDATE sessions SET mfa_at = clock_timestamp() - interval '25 minutes' WHERE user_id = :u"),
            {"u": env.actors["super_admin"].id},
        )
    stale_admin = env.call(
        "POST",
        f"/admin/privacy/{erasure_id}/decision",
        "super_admin",
        data={"decision": "approve", "reason": "Stale MFA check"},
    )
    assert stale_admin.status_code == 403
    assert stale_admin.json()["error"]["code"] == "mfa_required"

    # Refresh reviewer MFA and execute erasure decision!
    with env.db.writer.begin() as db:
        db.execute(
            text("UPDATE sessions SET mfa_at = clock_timestamp() WHERE user_id = :u"),
            {"u": env.actors["super_admin"].id},
        )

    applied = env.call(
        "POST",
        f"/admin/privacy/{erasure_id}/decision",
        "super_admin",
        data={"decision": "approve", "reason": "Approved erasure with active visit continuity and invoice hold"},
    )
    assert applied.status_code == 200, applied.text
    erased_req = applied.json()["privacy_request"]
    assert erased_req["status"] == "partially_completed"
    assert erased_req["partial_result"]["active_visits_protected"] == 1
    assert erased_req["partial_result"]["credentials_revoked"] is True
    assert erased_req["partial_result"]["reminders_disabled"] is True
    assert len(erased_req["partial_result"]["retained_items"]) == 1
    assert erased_req["partial_result"]["retained_items"][0]["resource_id"] == invoice_id
    assert "TAX-EG-2026-001" in erased_req["partial_result"]["retained_items"][0]["explanation_en"]

    # Verify all 7 copy paths recorded in privacy_erasure_ledger.
    ledger = {row["copy_path"]: row for row in erased_req["erasure_ledger"]}
    assert set(ledger.keys()) == {
        "live_db", "replicas", "search_indexes", "delivery_queues", "files", "exports", "backup_restore"
    }
    assert ledger["search_indexes"]["copy_state"] == "erased"
    assert ledger["delivery_queues"]["copy_state"] == "erased"
    assert ledger["exports"]["copy_state"] == "erased"
    assert ledger["live_db"]["copy_state"] == "restricted_by_hold"
    assert ledger["live_db"]["next_review_at"] is not None

    # 3. Verify credentials/sessions revoked & reminders disabled (hold does NOT reactivate credentials or reminders).
    assert env.call("GET", "/me/privacy-requests", "patient_a").status_code == 401
    assert env.call("GET", f"/files/{old_export_file_id}", "patient_a").status_code == 401
    assert svc.check_send_permitted(patient_a_pid, "reminders")["permitted"] is False

    # 4. Verify active confirmed visit STILL exists for clinic staff care continuity!
    with env.db.writer.connect() as db:
        appt_status = db.scalar(text("SELECT status FROM appointments WHERE id = :id"), {"id": active_appt_id})
    assert appt_status == "confirmed"
    staff_visit = env.call("GET", branch_a["path"] + f"/appointments/{active_appt_id}", "receptionist_a")
    assert staff_visit.status_code == 200, staff_visit.text
    assert staff_visit.json()["status"] == "confirmed"

    # 5. T17 BACKUP RESTORE SIMULATION: restore pre-deletion user, archive, and attachment copies!
    with env.db.writer.begin() as db:
        db.execute(text("""
            UPDATE users SET status = 'active', email = 'patient_a@example.invalid', display_name = 'Restored Ahmed'
            WHERE id = :u
        """), {"u": patient_a_uid})
        db.execute(text("""
            UPDATE patients SET status = 'active', display_name = 'Restored Ahmed'
            WHERE id = :p
        """), {"p": patient_a_pid})
        db.execute(text("""
            UPDATE files SET purged_at = NULL, scan_state = 'accepted'
            WHERE id IN (:f1, :f2)
        """), {"f1": old_export_file_id, "f2": old_attachment_id})
        db.execute(text("""
            UPDATE privacy_requests
            SET archive_payload = '{"restored":"stale"}'::jsonb, download_consumed_at = NULL
            WHERE id = :eid
        """), {"eid": exp_id})

    # Replay tombstones immediately after restore!
    replayed = env.call(
        "POST",
        "/admin/privacy/tombstones/replay",
        "super_admin",
        data={"subject_user_id": str(patient_a_uid)},
    )
    assert replayed.status_code == 200, replayed.text
    rep = replayed.json()
    assert rep["replayed_tombstones"] >= 6
    assert rep["files_repurged"] >= 2
    assert rep["exports_rewiped"] >= 1
    assert rep["subjects_reerased"] >= 2
    assert len(rep["retained_under_hold"]) == 1
    assert rep["retained_under_hold"][0]["resource_id"] == invoice_id

    # Verify old archive, attachment, and retrieval/search index entries are ALL DENIED by tombstones!
    assert svc.check_retrieval_access("file", old_export_file_id, subject_user_id=patient_a_uid)["allowed"] is False
    assert svc.check_retrieval_access("attachment", old_attachment_key, subject_user_id=patient_a_uid)["allowed"] is False
    assert svc.check_retrieval_access("search_index", f"patient:{patient_a_pid}", subject_user_id=patient_a_uid)["allowed"] is False
    assert svc.check_retrieval_access("retrieval_entry", f"user:{patient_a_uid}", subject_user_id=patient_a_uid)["allowed"] is False

    # Held invoice remains RESTRICTED & EXPLAINED (not erased, not browsable freely).
    inv_gate = svc.check_retrieval_access("invoice", invoice_id)
    assert inv_gate["allowed"] is False
    assert inv_gate["reason"] == "restricted_by_hold"
    assert inv_gate["authority_ref"] == "TAX-EG-2026-001"

    # 6. Release the legal hold and repeat the policy check -> clears restriction and completes erasure!
    released = env.call(
        "POST",
        f"/admin/privacy/holds/{hold_id}/release",
        "super_admin",
        data={"release_reason": "Statutory tax audit closed; preservation obligation ended"},
    )
    assert released.status_code == 200, released.text
    rel = released.json()
    assert rel["legal_hold"]["active"] is False
    assert rel["policy_reevaluation"]["remaining_active_holds"] == 0
    assert rel["policy_reevaluation"]["ledger_rows_released"] >= 1

    # Policy check after hold release clears hold restriction on the invoice.
    inv_after_release = svc.check_retrieval_access("invoice", invoice_id)
    assert inv_after_release["allowed"] is True
    assert inv_after_release["reason"] == "permitted"

    # Old tombstoned attachment/archive/index entries STILL stay permanently denied after hold release!
    assert svc.check_retrieval_access("attachment", old_attachment_key, subject_user_id=patient_a_uid)["allowed"] is False
    assert svc.check_retrieval_access("search_index", f"patient:{patient_a_pid}", subject_user_id=patient_a_uid)["allowed"] is False

    # 7. Non-overlapping retention rules + D04 provisional boundary check.
    now = datetime.now(timezone.utc)
    r1 = env.call(
        "POST",
        "/admin/privacy/retention-rules",
        "super_admin",
        data={
            "class": "billing_invoice",
            "purpose": "egypt_tax_record",
            "days": 1825,
            "disposition": "archive_restricted",
            "valid_from": now.isoformat(),
            "valid_until": (now + timedelta(days=365)).isoformat(),
        },
    )
    assert r1.status_code == 201, r1.text
    assert r1.json()["retention_rule"]["d04_approved"] is False

    # Overlapping window for same (clinic_id=None, class, purpose) MUST FAIL with 409 conflict!
    r_overlap = env.call(
        "POST",
        "/admin/privacy/retention-rules",
        "super_admin",
        data={
            "class": "billing_invoice",
            "purpose": "egypt_tax_record",
            "days": 730,
            "disposition": "erase",
            "valid_from": (now + timedelta(days=100)).isoformat(),
            "valid_until": (now + timedelta(days=500)).isoformat(),
        },
    )
    assert r_overlap.status_code == 409

    rules_list = env.call("GET", "/admin/privacy/retention-rules", "super_admin")
    assert rules_list.status_code == 200
    assert rules_list.json()["d04_production_purge_blocked"] is True


def test_t15_negative_permissions_cross_tenant_and_audit_excludes_pii(privacy_env):
    env, _, _, _ = privacy_env

    # Unauthenticated access -> 401 across ME, files, and ADM/AUD endpoints.
    assert env.call("GET", "/me/consents").status_code == 401
    assert env.call("GET", "/me/privacy-requests").status_code == 401
    assert env.call("GET", "/admin/privacy/requests").status_code == 401
    assert env.call("GET", "/admin/privacy/audit").status_code == 401

    # Shared phone correction on Patient A NEVER merges or alters Patient B's account (T15).
    c_a = env.call(
        "POST",
        "/me/contact-correction",
        "patient_a",
        data={"phone": "+201055551234", "reason": "Update my own contact number"},
    )
    assert c_a.status_code == 200, c_a.text
    c_b = env.call(
        "POST",
        "/me/contact-correction",
        "patient_b",
        data={"phone": "+201055551234", "reason": "Family shared handset number"},
    )
    assert c_b.status_code == 200, c_b.text
    assert c_a.json()["attributed_actor_id"] != c_b.json()["attributed_actor_id"]

    # Patient A and Patient B stay strictly separate subjects; neither can read the other's privacy requests.
    req_a = env.call("POST", "/me/privacy-requests", "patient_a", data={"kind": "export"})
    assert req_a.status_code == 202
    req_a_id = req_a.json()["privacy_request"]["id"]
    assert env.call("GET", f"/me/privacy-requests/{req_a_id}", "patient_b").status_code == 404
    assert env.call("POST", f"/me/privacy-requests/{req_a_id}/reissue", "patient_b").status_code == 404

    # Wrong audience -> 403.
    assert env.call("GET", "/admin/privacy/requests", "patient_a").status_code == 403
    assert env.call("GET", "/admin/privacy/holds", "receptionist_a").status_code == 403
    assert env.call("GET", "/admin/privacy/audit", "receptionist_a").status_code == 403
    assert env.call("GET", "/me/privacy-requests", "super_admin").status_code == 403

    # AUD endpoint strictly excludes raw phone, email, display names and archive payloads.
    audit = env.call("GET", "/admin/privacy/audit", "super_admin")
    assert audit.status_code == 200, audit.text
    body_str = str(audit.json())
    assert "+201055551234" not in body_str
    assert "patient_a@example.invalid" not in body_str
    assert "patient_b@example.invalid" not in body_str
    assert "archive" not in body_str

