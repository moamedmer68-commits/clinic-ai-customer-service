from datetime import timedelta
from fastapi.testclient import TestClient
from sqlalchemy import select
from main import create_app
from support import staff_auth
from support.handoff import create_handoff_case
from langchain_core.messages import HumanMessage


def test_named_roles_sessions_audit_and_metrics(monkeypatch, tmp_path):
    monkeypatch.setenv("STAFF_AUTH_MODE", "named")
    monkeypatch.setenv("STAFF_REVIEW_TOKEN", "legacy-not-accepted")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("PATIENT_DATABASE_URL", "sqlite:///" + (tmp_path/"accounts.sqlite3").as_posix())
    monkeypatch.setenv("HANDOFF_DB_PATH", str(tmp_path/"handoffs.sqlite3"))
    case = create_handoff_case([HumanMessage(content="Synthetic case")], "human_requested")
    path = "/staff/handoffs/" + case["case_id"]
    with TestClient(create_app()) as client:
        factory = client.app.state.security_session_factory
        with factory() as db:
            ids = {role: staff_auth.provision(db, role, "synthetic-password", role).id for role in staff_auth.ROLES}
        assert client.get("/staff/handoffs", headers={"X-Staff-Review-Key":"legacy-not-accepted"}).status_code == 401
        assert client.get("/staff/console").status_code == 200
        def login(role):
            r = client.post("/staff/login", json={"username":role,"password":"synthetic-password"})
            assert r.status_code == 200
            return {"Authorization":"Bearer "+r.json()["access_token"]}
        viewer, support, admin = [login(r) for r in ("viewer","support","admin")]
        assert client.get(path, headers=viewer).status_code == 200
        assert client.patch(path, headers=viewer,json={"status":"acknowledged"}).status_code == 403
        assert client.get("/staff/pending-registrations",headers=support).status_code == 403
        assert client.patch(path, headers=support,json={"status":"acknowledged"}).status_code == 200
        assert client.get("/staff/ops/metrics",headers=support).status_code == 403
        assert client.get("/staff/pending-registrations",headers=admin).status_code == 200
        result = client.get("/staff/ops/metrics",headers=admin)
        assert result.status_code == 200 and result.json()["responses"]["http_4xx"] >= 3
        assert client.post("/staff/logout",headers=viewer).status_code == 200
        assert client.get(path,headers=viewer).status_code == 401
        with factory() as db:
            rows = db.scalars(select(staff_auth.StaffAudit)).all()
            assert any(r.staff_id == ids["support"] and r.action == "handoff:acknowledged" for r in rows)
            assert staff_auth.disable(db,"support")
            token = admin["Authorization"].split()[1]
            session = db.get(staff_auth.StaffSession,staff_auth.digest(token))
            session.expires_at = staff_auth.now()-timedelta(seconds=1)
            db.commit()
        assert client.get(path,headers=support).status_code == 401
        assert client.get(path,headers=admin).status_code == 401
        for _ in range(5):
            assert client.post("/staff/login",json={"username":"unknown","password":"wrong"}).status_code == 401
        assert client.post("/staff/login",json={"username":"unknown","password":"wrong"}).status_code == 429
