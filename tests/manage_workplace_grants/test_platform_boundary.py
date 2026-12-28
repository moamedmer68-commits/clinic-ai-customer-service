from sqlalchemy import text


def test_named_platform_session_cannot_write_or_inspect_clinic_grants(workplace):
    w = workplace
    with w.db.writer.begin() as db:
        db.execute(text("UPDATE users SET audience='platform' WHERE id=:id"), {"id": w.staff["wrong"].id})
        db.execute(text("UPDATE sessions SET audience='platform' WHERE user_id=:id"), {"id": w.staff["wrong"].id})
    member, grant = w.grants["dual", w.clinic]
    denied = w.call("PATCH", f"{w.members}/{member}", "wrong", data={"grant_id": str(grant), "action": "suspend"},
                    headers={"If-Match": '"1"'})
    assert denied.status_code in (401, 403) and str(member) not in denied.text
    assert w.call("GET", w.members, "wrong").status_code in (401, 403)
    with w.db.writer.connect() as db:
        assert db.scalar(text("SELECT status FROM clinic_memberships WHERE id=:id"), {"id": member}) == "active"
    assert not any("/admin/users" in path for path in w.app.openapi()["paths"] if path.startswith("/api/v1/"))
