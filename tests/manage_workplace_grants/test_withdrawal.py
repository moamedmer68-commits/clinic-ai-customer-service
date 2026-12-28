from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import text


def test_two_owners_cannot_remove_the_last_owner(workplace):
    w = workplace
    synchronized = Barrier(2)

    def withdraw(actor):
        member, grant = w.grants[actor, w.clinic]
        synchronized.wait(timeout=15)
        return w.call("PATCH", f"{w.members}/{member}", actor, data={
            "action": "revoke", "grant_id": str(grant),
        }, headers={"If-Match": '"1"'})

    with ThreadPoolExecutor(max_workers=2) as pool:
        contenders = [pool.submit(withdraw, actor) for actor in ("owner", "reviewer")]
        results = [future.result(timeout=30) for future in contenders]
    assert sorted(r.status_code for r in results) == [200, 409], [(r.status_code, r.json()) for r in results]
    with w.db.writer.connect() as db:
        assert db.scalar(text("""
            SELECT count(*) FROM user_roles g JOIN roles r ON r.id=g.role_id
            WHERE g.clinic_id=:clinic AND r.code='clinic_owner' AND g.revoked_at IS NULL
        """), {"clinic": w.clinic}) == 1


def test_owner_transfer_keeps_live_ownership_and_rechecks_approval(workplace):
    w = workplace
    created = w.invite(role="clinic_owner", branch=None)
    assert created.status_code == 201, created.json()
    assert created.json()["status"] == "awaiting_approval"
    review = w.call("POST", f"{w.invitations}/{created.json()['id']}/approve", "reviewer")
    assert review.status_code == 200, review.json()
    proof = w.mailbox.latest(w.staff["invitee"])
    accepted = w.call("POST", "/invitations/accept", "invitee", data={"proof": proof})
    assert accepted.status_code == 200, accepted.json()
    with w.db.writer.connect() as db:
        owners = set(db.scalars(text("""
            SELECT g.user_id FROM user_roles g JOIN roles r ON r.id=g.role_id
            WHERE g.clinic_id=:clinic AND r.code='clinic_owner' AND g.revoked_at IS NULL
        """), {"clinic": w.clinic}))
        assert owners == {w.staff["reviewer"].id, w.staff["invitee"].id}


def test_invite_revocation_and_clinic_suspension_preserve_other_scope(workplace):
    w = workplace
    offer = w.invite()
    assert offer.status_code == 201, offer.json()
    resource = f"{w.invitations}/{offer.json()['id']}"
    assert w.call("DELETE", resource, "foreign").status_code == 404
    assert w.call("DELETE", resource, "owner").status_code == 204
    proof = w.mailbox.latest(w.staff["invitee"])
    denied = w.call("POST", "/invitations/accept", "invitee", data={"proof": proof})
    assert denied.status_code in (404, 409, 410)

    first = f"/clinics/{w.clinic}/branches/{w.east}/roster"
    second = f"/clinics/{w.other_clinic}/branches/{w.other_east}/roster"
    initial = w.call("GET", "/me/workplaces", "dual")
    assert initial.status_code == 200, initial.json()
    assert {entry["clinic_id"] for entry in initial.json()["items"]} == {str(w.clinic), str(w.other_clinic)}
    assert w.call("GET", first, "dual").status_code == 200
    member, grant = w.grants["dual", w.clinic]
    suspended = w.call("PATCH", f"{w.members}/{member}", "owner", data={
        "action": "suspend", "grant_id": str(grant),
    }, headers={"If-Match": '"1"'})
    assert suspended.status_code == 200, suspended.json()
    assert w.call("GET", first, "dual").status_code == 404
    assert w.call("GET", second, "dual").status_code == 200
    remaining = w.call("GET", "/me/workplaces", "dual")
    assert {entry["clinic_id"] for entry in remaining.json()["items"]} == {str(w.other_clinic)}
