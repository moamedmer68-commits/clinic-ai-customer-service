from sqlalchemy import text

from clinic_platform.identity.crypto import token_digest


def test_manager_ceiling_and_cross_clinic_decisions_are_audited(workplace):
    w = workplace
    assert w.invite(actor="manager", branch="west").status_code == 404
    for output in (w.invite(actor="manager", role="clinic_manager"),
                   w.invite(actor="manager", role="doctor"),
                   w.invite(actor="dual")):
        assert output.status_code == 403, output.json()
    for actor in ("wrong", "foreign"):
        denied = w.call("GET", f"{w.members}?branch_id={w.east}", actor)
        absent = w.call("GET", f"/clinics/{w.staff['wrong'].id}/members?branch_id={w.east}", actor)
        assert denied.status_code == absent.status_code == 404
        assert denied.json()["error"] == absent.json()["error"]
        assert "Synthetic dual" not in denied.text
    ok = w.invite(actor="manager")
    assert ok.status_code == 201, ok.json()
    with w.db.writer.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM invitations")) == 1
        rows = db.execute(text("""
            SELECT actor_id, result, reason_code, resource_id FROM audit_logs
            WHERE action='workplace_create' AND result='deny'
        """)).all()
        assert len(rows) == 4
        assert all(row.actor_id and row.resource_id is None for row in rows)
        assert sorted(row.reason_code for row in rows) == ["forbidden", "forbidden", "forbidden", "not_found"]


def test_independent_approval_and_fresh_mfa(workplace):
    w = workplace
    request = w.invite(role="clinic_manager")
    assert request.status_code == 201, request.json()
    assert request.json()["status"] == "awaiting_approval" and not w.mailbox.messages
    decision = f"{w.invitations}/{request.json()['id']}/approve"
    assert w.call("POST", decision, "owner").status_code == 403
    assert w.call("POST", decision, "manager").status_code == 403
    assert w.call("POST", decision, "foreign").status_code == 404
    with w.db.writer.begin() as db:
        db.execute(text("UPDATE sessions SET mfa_at=statement_timestamp()-interval '16 minutes' WHERE token_digest=:digest"),
                   {"digest": token_digest(w.staff["reviewer"].token)})
    stale = w.call("POST", decision, "reviewer")
    assert stale.status_code == 403 and stale.json()["error"]["code"] == "mfa_required"
    with w.db.writer.begin() as db:
        db.execute(text("UPDATE sessions SET mfa_at=statement_timestamp() WHERE token_digest=:digest"),
                   {"digest": token_digest(w.staff["reviewer"].token)})
    approved = w.call("POST", decision, "reviewer", key="independent-approval")
    assert approved.status_code == 200, approved.json()
    assert approved.json()["status"] == "pending" and len(w.mailbox.messages) == 1
    same = w.call("POST", decision, "reviewer", key="independent-approval")
    assert same.status_code == 200 and len(w.mailbox.messages) == 1
    proof = w.mailbox.latest(w.staff["invitee"])
    accepted = w.call("POST", "/invitations/accept", "invitee", data={"proof": proof})
    assert accepted.status_code == 200 and accepted.json()["role"] == "clinic_manager"


def test_member_change_requires_current_revision_and_scope(workplace):
    w = workplace
    member, grant = w.grants["dual", w.clinic]
    members = w.call("GET", f"{w.members}?branch_id={w.east}", "owner")
    assert members.status_code == 200, members.json()
    version = next(row["revision"] for row in members.json()["items"] if row["id"] == str(member))
    amendment = {"grant_id": str(grant), "action": "replace", "role": "doctor", "branch_id": str(w.west)}
    stale = w.call("PATCH", f"{w.members}/{member}", "owner", data=amendment, headers={"If-Match": f'"{version + 1}"'})
    assert stale.status_code == 412
    manager = w.call("PATCH", f"{w.members}/{member}", "manager", data=amendment, headers={"If-Match": f'"{version}"'})
    assert manager.status_code in (403, 404)
    changed = w.call("PATCH", f"{w.members}/{member}", "owner", data=amendment, headers={"If-Match": f'"{version}"'})
    assert changed.status_code == 200, changed.json()
    assert changed.json()["revision"] > version
    assert [(g["role"], g["branch_id"]) for g in changed.json()["grants"]] == [("doctor", str(w.west))]


def test_owner_in_clinic_a_working_as_doctor_in_clinic_b_has_no_manager_authority_in_b(workplace):
    w = workplace
    with w.db.writer.begin() as db:
        doctor_role = db.scalar(text("SELECT id FROM roles WHERE code='doctor'"))
        member_b = db.scalar(text("""
            INSERT INTO clinic_memberships (clinic_id, user_id, status, display_name)
            VALUES (:clinic, :uid, 'active', 'Synthetic owner') RETURNING id
        """), {"clinic": w.other_clinic, "uid": w.staff["owner"].id})
        db.execute(text("""
            INSERT INTO user_roles (user_id, role_id, clinic_id, membership_id, branch_id, granted_by)
            VALUES (:uid, :role, :clinic, :member, :branch, :granter)
        """), {"uid": w.staff["owner"].id, "role": doctor_role, "clinic": w.other_clinic,
               "member": member_b, "branch": w.other_east, "granter": w.staff["foreign"].id})

    invite_in_b = w.call("POST", f"/clinics/{w.other_clinic}/invitations", "owner", data={
        "recipient_email": w.staff["invitee"].email,
        "role": "receptionist",
        "branch_id": str(w.other_east),
        "resend": False,
    })
    assert invite_in_b.status_code == 403
    dual_member_b, dual_grant_b = w.grants["dual", w.other_clinic]
    edit_in_b = w.call("PATCH", f"/clinics/{w.other_clinic}/members/{dual_member_b}", "owner", data={
        "grant_id": str(dual_grant_b), "action": "revoke",
    }, headers={"If-Match": '"1"'})
    assert edit_in_b.status_code in (403, 404)
    list_in_b = w.call("GET", f"/clinics/{w.other_clinic}/members?branch_id={w.other_east}", "owner")
    assert list_in_b.status_code in (403, 404) and "Synthetic dual" not in list_in_b.text
    with w.db.writer.connect() as db:
        assert db.scalar(text("SELECT status FROM clinic_memberships WHERE id=:id"), {"id": dual_member_b}) == "active"
        assert db.scalar(text("SELECT revoked_at FROM user_roles WHERE id=:id"), {"id": dual_grant_b}) is None
