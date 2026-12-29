from sqlalchemy import text


def test_recipient_preview_accept_and_replay(workplace):
    w = workplace
    created = w.invite(key="create-once")
    assert created.status_code == 201, created.json()
    offer = created.json()
    assert offer["status"] == "pending"
    assert offer["role"] == "receptionist"
    assert offer["clinic_id"] == str(w.clinic) and offer["branch_id"] == str(w.east)
    proof = w.mailbox.latest(w.staff["invitee"])
    assert proof not in created.text and w.staff["invitee"].email not in created.text
    assert w.mailbox.messages[-1][2] <= 86400

    wrong = w.call("POST", "/invitations/preview", "wrong", data={"proof": proof})
    assert wrong.status_code == 404 and str(w.clinic) not in wrong.text
    patient = w.call("POST", "/invitations/accept", "patient", data={"proof": proof})
    assert patient.status_code in (401, 403) and str(w.clinic) not in patient.text
    shown = w.call("POST", "/invitations/preview", "invitee", data={"proof": proof})
    assert shown.status_code == 200, shown.json()
    assert shown.json()["role"] == "receptionist"
    assert shown.json()["clinic_name"] == "Synthetic A"
    assert shown.json()["branch_name"] == "East"
    assert shown.headers["Cache-Control"] == "no-store"

    accepted = w.call("POST", "/invitations/accept", "invitee", data={"proof": proof}, key="accept-once")
    assert accepted.status_code == 200, accepted.json()
    assert accepted.json()["status"] == "accepted"
    replay = w.call("POST", "/invitations/accept", "invitee", data={"proof": proof}, key="accept-replay")
    assert replay.status_code == 409
    with w.db.writer.connect() as db:
        assert db.scalar(text("""
            SELECT count(*) FROM user_roles WHERE user_id=:user_id AND clinic_id=:clinic
                AND branch_id=:branch AND revoked_at IS NULL
        """), {"user_id": w.staff["invitee"].id, "clinic": w.clinic, "branch": w.east}) == 1
        assert db.scalar(text("""
            SELECT count(*) FROM audit_logs WHERE action='workplace_accept' AND result='allow'
        """)) == 1


def test_duplicate_resend_and_decline(workplace):
    w = workplace
    first = w.invite(key="retry-safe")
    assert first.status_code == 201, first.json()
    proof = w.mailbox.latest(w.staff["invitee"])
    retry = w.invite(key="retry-safe")
    assert retry.status_code == 201 and retry.json()["id"] == first.json()["id"]
    assert len(w.mailbox.messages) == 1
    assert w.invite().status_code == 409
    assert w.invite(branch="west", key="retry-safe").status_code == 409
    next_offer = w.invite(resend=True)
    assert next_offer.status_code == 201, next_offer.json()
    assert next_offer.json()["id"] != first.json()["id"]
    assert w.call("POST", "/invitations/accept", "invitee", data={"proof": proof}).status_code in (404, 409, 410)
    new_proof = w.mailbox.latest(w.staff["invitee"])
    assert new_proof != proof
    declined = w.call("POST", "/invitations/decline", "invitee", data={"proof": new_proof})
    assert declined.status_code == 200, declined.json()
    assert declined.json()["status"] == "declined"
    assert w.call("POST", "/invitations/accept", "invitee", data={"proof": new_proof}).status_code == 409
    with w.db.writer.connect() as db:
        rows = db.execute(text("SELECT accepted_at, rejected_at, revoked_at FROM invitations ORDER BY created_at")).all()
        assert len(rows) == 2 and rows[0].revoked_at and rows[1].rejected_at
        assert all(row.accepted_at is None for row in rows)


def test_expired_and_removed_identity_binding_cannot_accept(workplace):
    w = workplace
    assert w.invite(recipient="unverified").status_code in (403, 404)
    assert w.invite(recipient="patient").status_code in (403, 404)
    offer = w.invite()
    assert offer.status_code == 201, offer.json()
    with w.db.writer.begin() as db:
        span = db.scalar(text("SELECT extract(epoch from expires_at - created_at) FROM invitations"))
        assert span == 86400
        db.execute(text("ALTER TABLE invitations DISABLE TRIGGER directory_version"))
        db.execute(text("""
            UPDATE invitations SET created_at=statement_timestamp()-interval '25 hours',
                  expires_at=statement_timestamp()-interval '1 hour' WHERE id=:id
        """), {"id": offer.json()["id"]})
        db.execute(text("ALTER TABLE invitations ENABLE TRIGGER directory_version"))
    proof = w.mailbox.latest(w.staff["invitee"])
    assert w.call("POST", "/invitations/accept", "invitee", data={"proof": proof}).status_code == 410
    second = w.invite()
    assert second.status_code == 201, second.json()
    with w.db.writer.begin() as db:
        db.execute(text("""
            UPDATE workplace_verified_recipients SET revoked_at=statement_timestamp() WHERE user_id=:id
        """), {"id": w.staff["invitee"].id})
    proof = w.mailbox.latest(w.staff["invitee"])
    assert w.call("POST", "/invitations/accept", "invitee", data={"proof": proof}).status_code in (403, 404)


def test_revoked_inviter_and_delivery_or_audit_failure_leave_no_grant(workplace):
    w = workplace
    made = w.invite(actor="manager")
    assert made.status_code == 201, made.json()
    proof = w.mailbox.latest(w.staff["invitee"])
    with w.db.writer.begin() as db:
        db.execute(text("UPDATE user_roles SET revoked_at=statement_timestamp() WHERE id=:id"),
                   {"id": w.grants["manager", w.clinic][1]})
    assert w.call("POST", "/invitations/accept", "invitee", data={"proof": proof}).status_code in (403, 404, 409)

    w.mailbox.available = False
    assert w.invite(recipient="wrong").status_code == 503
    w.mailbox.available = True
    with w.db.writer.begin() as db:
        db.execute(text("""
            CREATE FUNCTION deny_audit_fixture() RETURNS trigger LANGUAGE plpgsql AS
            $$ BEGIN RAISE EXCEPTION 'synthetic audit outage'; END; $$
        """))
        db.execute(text("CREATE TRIGGER deny_audit_fixture BEFORE INSERT ON audit_logs FOR EACH ROW EXECUTE FUNCTION deny_audit_fixture()"))
    denied = w.invite(recipient="wrong")
    assert denied.status_code == 503 and "synthetic audit" not in denied.text
    with w.db.writer.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM invitations")) == 1
        assert db.scalar(text("SELECT count(*) FROM user_roles WHERE user_id=:id"), {"id": w.staff["invitee"].id}) == 0
