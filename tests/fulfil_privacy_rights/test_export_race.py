"""US1 tests: atomic one-time export download race, isolation, withdrawal/expiry denial, reissue & audit hygiene."""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from sqlalchemy import text

from tests.fulfil_privacy_rights.conftest import fetch_slots, terms_from_slot


def test_us1_concurrent_export_download_race_and_verified_reissue(privacy_env):
    env, branches, day1, day2 = privacy_env
    branch_a, branch_b = branches[0], branches[1]

    # Seed visits for BOTH Patient A (Clinic A) and Patient B (Clinic B) to prove zero cross-tenant leakage.
    slot_a = fetch_slots(env, branch_a, day1)[0]
    book_a = env.call("POST", branch_a["path"] + "/appointments", "patient_a", data=terms_from_slot(branch_a, slot_a))
    assert book_a.status_code == 201, book_a.text
    appt_a_ref = book_a.json()["receipt"]["public_reference"]

    slot_b = fetch_slots(env, branch_b, day2)[0]
    book_b = env.call("POST", branch_b["path"] + "/appointments", "patient_b", data=terms_from_slot(branch_b, slot_b))
    assert book_b.status_code == 201, book_b.text
    appt_b_ref = book_b.json()["receipt"]["public_reference"]

    # Patient A submits an export request (202 with due date & appeal path; idempotent replay returns 200).
    req_key = f"export-req-{uuid4().hex}"
    created = env.call("POST", "/me/privacy-requests", "patient_a", key=req_key, data={"kind": "export", "note": "Need my records"})
    assert created.status_code == 202, created.text
    req_obj = created.json()["privacy_request"]
    req_id = req_obj["id"]
    assert req_obj["public_reference"].startswith("PR-")
    assert req_obj["due_at"] is not None
    assert req_obj["appeal_path"] == "/me/help?topic=privacy_appeal"

    replay = env.call("POST", "/me/privacy-requests", "patient_a", key=req_key, data={"kind": "export", "note": "Need my records"})
    assert replay.status_code == 200
    assert replay.json()["replayed"] is True
    assert replay.json()["privacy_request"]["id"] == req_id

    # Patient B cannot read Patient A's request (indistinguishable 404).
    foreign_get = env.call("GET", f"/me/privacy-requests/{req_id}", "patient_b")
    assert foreign_get.status_code == 404

    # Designated platform reviewer approves the export -> generates single-use file (<= 24h expiry).
    decided = env.call(
        "POST",
        f"/admin/privacy/{req_id}/decision",
        "super_admin",
        data={"decision": "approve", "reason": "Verified subject export approved"},
    )
    assert decided.status_code == 200, decided.text
    ready = decided.json()["privacy_request"]
    assert ready["status"] == "ready"
    assert ready["download_available"] is True
    file_id = ready["result_file_id"]
    assert file_id is not None

    # Patient B cannot download Patient A's export file (indistinguishable 404).
    assert env.call("GET", f"/files/{file_id}", "patient_b").status_code == 404
    # Staff audience cannot download patient export (403).
    assert env.call("GET", f"/files/{file_id}", "receptionist_a").status_code == 403

    # RACE: two concurrent downloads by Patient A -> EXACTLY ONE succeeds (200) and the second FAILS (410).
    def attempt_download(_idx: int):
        return env.call("GET", f"/files/{file_id}", "patient_a")

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt_download, [1, 2]))

    statuses = sorted(r.status_code for r in results)
    assert statuses == [200, 410], [r.text for r in results]

    winner = next(r for r in results if r.status_code == 200).json()
    archive = winner["archive"]
    assert archive["subject"]["user_id"] == str(env.actors["patient_a"].id)
    assert [a["public_reference"] for a in archive["appointments"]] == [appt_a_ref]
    # Zero foreign tenant data, zero passwords/secrets/internal notes.
    serialized = str(archive)
    assert appt_b_ref not in serialized
    assert "patient_b@example.invalid" not in serialized
    assert "منى كريم" not in serialized
    assert "password_hash" not in serialized
    assert "token_digest" not in serialized
    assert "ar-EG" in archive["summary"] and "en-EG" in archive["summary"]

    # Audit log strictly excludes archive contents & PII.
    audit_res = env.call("GET", "/admin/privacy/audit", "super_admin")
    assert audit_res.status_code == 200, audit_res.text
    audit_text = str(audit_res.json())
    assert "privacy_export_download" in audit_text
    assert appt_a_ref not in audit_text
    assert "أحمد طارق" not in audit_text
    assert "patient_a@example.invalid" not in audit_text

    # Reissue requires fresh verification: expire Patient A's mfa_at -> 403 mfa_required.
    with env.db.writer.begin() as db:
        db.execute(
            text("UPDATE sessions SET mfa_at = clock_timestamp() - interval '30 minutes' WHERE user_id = :u"),
            {"u": env.actors["patient_a"].id},
        )
    stale_reissue = env.call("POST", f"/me/privacy-requests/{req_id}/reissue", "patient_a")
    assert stale_reissue.status_code == 403
    assert stale_reissue.json()["error"]["code"] == "mfa_required"

    # Fresh step-up succeeds -> issues a new single-use file_id.
    with env.db.writer.begin() as db:
        db.execute(
            text("UPDATE sessions SET mfa_at = clock_timestamp() WHERE user_id = :u"),
            {"u": env.actors["patient_a"].id},
        )
    reissued = env.call("POST", f"/me/privacy-requests/{req_id}/reissue", "patient_a")
    assert reissued.status_code == 200, reissued.text
    new_file_id = reissued.json()["privacy_request"]["result_file_id"]
    assert new_file_id != file_id

    # Third attempt AFTER withdrawal of privacy consent -> MUST FAIL (410).
    withdrawn = env.call(
        "POST",
        "/me/consents",
        "patient_a",
        data={"purpose": "privacy", "decision": "withdrawn", "policy_version": "2026-12-v1"},
    )
    assert withdrawn.status_code == 201, withdrawn.text
    third_after_withdrawal = env.call("GET", f"/files/{new_file_id}", "patient_a")
    assert third_after_withdrawal.status_code == 410

    # Also prove expired download link fails even when consent is restored.
    env.call(
        "POST",
        "/me/consents",
        "patient_a",
        data={"purpose": "privacy", "decision": "granted", "policy_version": "2026-12-v1"},
    )
    with env.db.writer.begin() as db:
        db.execute(
            text("""
                UPDATE privacy_requests
                SET download_generated_at = statement_timestamp() - interval '25 hours',
                    download_expires_at = statement_timestamp() - interval '1 hour'
                WHERE id = :rid
            """),
            {"rid": req_id},
        )
    after_expiry = env.call("GET", f"/files/{new_file_id}", "patient_a")
    assert after_expiry.status_code == 410
