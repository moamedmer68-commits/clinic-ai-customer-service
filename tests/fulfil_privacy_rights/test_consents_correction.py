"""US2 tests: bilingual required vs optional consents, attributable contact correction, and send withdrawal enforcement."""

from uuid import UUID

from sqlalchemy import text


def test_us2_contact_correction_preserves_consent_withdrawal_and_blocks_reminders(privacy_env):
    env, _, _, _ = privacy_env
    svc = env.app.state.privacy_rights

    with env.db.writer.connect() as db:
        patient_a_id = UUID(str(db.scalar(
            text("SELECT id FROM patients WHERE user_id = :u"),
            {"u": env.actors["patient_a"].id},
        )))

    # 1. GET /me/consents separates required vs optional purposes in both ar-EG and en-EG.
    listed = env.call("GET", "/me/consents", "patient_a", locale="ar-EG")
    assert listed.status_code == 200, listed.text
    payload = listed.json()
    req_purposes = {item["purpose"] for item in payload["required_purposes"]}
    opt_purposes = {item["purpose"] for item in payload["optional_purposes"]}
    assert req_purposes == {"terms", "privacy", "account_processing", "platform_support"}
    assert opt_purposes == {"reminders", "clinic_updates", "feedback"}
    for item in payload["required_purposes"] + payload["optional_purposes"]:
        assert item["labels"]["ar"] and item["labels"]["en"]
        assert item["descriptions"]["ar"] and item["descriptions"]["en"]

    # 2. Grant reminders -> send check permits reminders.
    grant = env.call(
        "POST",
        "/me/consents",
        "patient_a",
        data={"purpose": "reminders", "decision": "granted", "policy_version": "2026-12-v1"},
    )
    assert grant.status_code == 201, grant.text
    assert svc.check_send_permitted(patient_a_id, "reminders")["permitted"] is True

    # 3. Withdraw reminders -> latest effective decision wins; send check denies reminders.
    withdraw = env.call(
        "POST",
        "/me/consents",
        "patient_a",
        data={"purpose": "reminders", "decision": "withdrawn", "policy_version": "2026-12-v1"},
    )
    assert withdraw.status_code == 201, withdraw.text
    denied_send = svc.check_send_permitted(patient_a_id, "reminders")
    assert denied_send["permitted"] is False
    assert denied_send["reason"] == "consent_withdrawn"

    # 4. Patient disputes and corrects their phone without accepting ANY optional purpose.
    corrected = env.call(
        "POST",
        "/me/contact-correction",
        "patient_a",
        data={
            "phone": "+201099887766",
            "display_name": "أحمد طارق المعدل",
            "reason": "Old phone number was entered with a typo during clinic visit",
        },
    )
    assert corrected.status_code == 200, corrected.text
    c_body = corrected.json()
    assert c_body["attributed_actor_id"] == str(env.actors["patient_a"].id)
    assert set(c_body["corrected_fields"]) == {"phone", "display_name"}
    assert c_body["phone"] == "+201099887766"
    assert c_body["optional_consents_preserved"].get("reminders") == "withdrawn"

    # 5. Later sends MUST STILL respect the withdrawal of reminders (never silently re-granted).
    still_denied = svc.check_send_permitted(patient_a_id, "reminders")
    assert still_denied["permitted"] is False
    assert still_denied["reason"] == "consent_withdrawn"
    assert svc.check_send_permitted(patient_a_id, "clinic_updates")["permitted"] is False

    # 6. Correction is attributable in audit_logs and patient's privacy_requests list.
    my_reqs = env.call("GET", "/me/privacy-requests", "patient_a")
    assert my_reqs.status_code == 200
    correction_reqs = [r for r in my_reqs.json()["items"] if r["kind"] == "correction"]
    assert len(correction_reqs) == 1
    assert correction_reqs[0]["status"] == "completed"
    assert correction_reqs[0]["details"]["attributed_actor_id"] == str(env.actors["patient_a"].id)
    assert correction_reqs[0]["details"]["optional_consents_untouched"] is True

    # 7. Staff cannot call patient ME consent/correction endpoints (403).
    assert env.call("GET", "/me/consents", "receptionist_a").status_code == 403
    assert env.call(
        "POST",
        "/me/contact-correction",
        "receptionist_a",
        data={"phone": "+201011223344", "reason": "Unauthorized staff attempt"},
    ).status_code == 403
