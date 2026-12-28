from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import text


def test_twenty_acceptance_races_survive_exactly_once(workplace):
    w = workplace
    for _ in range(20):
        created = w.invite()
        assert created.status_code == 201, created.json()
        proof = w.mailbox.latest(w.staff["invitee"])
        synchronized = Barrier(2)

        def accept():
            synchronized.wait(timeout=15)
            return w.call("POST", "/invitations/accept", "invitee", data={"proof": proof})

        with ThreadPoolExecutor(max_workers=2) as pool:
            contenders = [pool.submit(accept) for _ in range(2)]
            results = [future.result(timeout=30) for future in contenders]
        assert sorted(r.status_code for r in results) == [200, 409], [(r.status_code, r.json()) for r in results]
        with w.db.writer.begin() as db:
            grant = db.execute(text("""
                SELECT id FROM user_roles WHERE user_id=:actor AND clinic_id=:clinic AND branch_id=:branch
                    AND revoked_at IS NULL
            """), {"actor": w.staff["invitee"].id, "clinic": w.clinic, "branch": w.east}).scalar_one()
            db.execute(text("UPDATE user_roles SET revoked_at=statement_timestamp() WHERE id=:grant"), {"grant": grant})

    with w.db.writer.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM invitations WHERE accepted_at IS NOT NULL")) == 20
        for result in ("allow", "deny"):
            assert db.scalar(text("""
                SELECT count(*) FROM audit_logs WHERE action='workplace_accept' AND result=:result
            """), {"result": result}) == 20


def test_accept_retry_after_ambiguous_completion_reconciles_safely(workplace):
    w = workplace
    created = w.invite(key="ambiguous-create")
    assert created.status_code == 201, created.json()
    proof = w.mailbox.latest(w.staff["invitee"])
    first = w.call("POST", "/invitations/accept", "invitee", data={"proof": proof}, key="ambiguous-accept")
    assert first.status_code == 200 and first.json()["status"] == "accepted"
    retry = w.call("POST", "/invitations/accept", "invitee", data={"proof": proof}, key="ambiguous-accept")
    assert retry.status_code == 200 and retry.json()["id"] == first.json()["id"]
    replay = w.call("POST", "/invitations/accept", "invitee", data={"proof": proof}, key="different-key")
    assert replay.status_code == 409
    second_offer = w.invite(branch="west", key="second-create")
    assert second_offer.status_code == 201, second_offer.json()
    second_proof = w.mailbox.latest(w.staff["invitee"])
    mismatched = w.call("POST", "/invitations/accept", "invitee", data={"proof": second_proof}, key="ambiguous-accept")
    assert mismatched.status_code == 409
    with w.db.writer.connect() as db:
        assert db.scalar(text("""
            SELECT count(*) FROM user_roles WHERE user_id=:actor AND clinic_id=:clinic
                AND branch_id=:branch AND revoked_at IS NULL
        """), {"actor": w.staff["invitee"].id, "clinic": w.clinic, "branch": w.east}) == 1
        assert db.scalar(text("""
            SELECT count(*) FROM user_roles WHERE user_id=:actor AND clinic_id=:clinic
                AND branch_id=:branch AND revoked_at IS NULL
        """), {"actor": w.staff["invitee"].id, "clinic": w.clinic, "branch": w.west}) == 0
