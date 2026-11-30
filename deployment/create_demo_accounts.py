"""Create two local synthetic patient accounts; never use a configured production DB."""
import json
import os
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DEMO = ROOT / "runtime-data-demo"


def main():
    DEMO.mkdir(exist_ok=True)
    if DEMO.is_symlink() or DEMO.resolve() != DEMO:
        raise RuntimeError("Demo directory must be a real directory inside the repository")
    db = DEMO / "demo_patient_accounts.sqlite3"
    if db.is_symlink():
        raise RuntimeError("Refusing a symlinked demo database")
    os.environ.update({
        "PATIENT_DATABASE_URL": "sqlite:///" + db.as_posix(),
        "GEMINI_API_KEY": "",
        "PATIENT_AUTH_REQUIRED": "true",
        "CHECKPOINT_DB_PATH": str(DEMO / "conversations.sqlite3"),
        "HANDOFF_DB_PATH": str(DEMO / "handoffs.sqlite3"),
        "PENDING_ACTION_DB_PATH": str(DEMO / "pending_actions.sqlite3"),
    })
    from fastapi.testclient import TestClient
    from sqlalchemy import select
    from main import create_app
    from patient_accounts import PatientSession

    def bearer(token):
        return {"Authorization": "Bearer " + token}

    with TestClient(create_app()) as client:
        records = []
        tokens = []
        suffix = secrets.token_hex(4)
        for number in (1, 2):
            email = f"demo{number}.{suffix}@caredesk.test"
            password = secrets.token_urlsafe(22)
            result = client.post("/patients/register", json={
                "full_name": f"Demo Patient {number}", "email": email,
                "password": password,
            })
            assert result.status_code == 201, ("registration", result.status_code)
            data = result.json()
            patient_id = data["patient"]["patient_id"]
            token = data["access_token"]
            assert client.get("/patients/me", headers=bearer(token)).json()["patient"]["patient_id"] == patient_id
            login = client.post("/patients/login", json={"email": email, "password": password})
            assert login.status_code == 200
            login_token = login.json()["access_token"]
            assert client.post("/patients/logout", headers=bearer(login_token)).status_code == 200
            assert client.get("/patients/me", headers=bearer(login_token)).status_code == 401
            records.append({"email": email, "password": password, "patient_id": patient_id})
            tokens.append(token)

        assert records[0]["patient_id"] != records[1]["patient_id"]
        for i in (0, 1):
            response = client.post("/patient/execute", headers=bearer(tokens[i]), json={
                "id_number": int(records[1-i]["patient_id"]), "messages": "Synthetic isolation test"
            })
            assert response.status_code == 403
        # Registration sessions are explicitly revoked. Expiry is tested with a new session.
        for token in tokens:
            assert client.post("/patients/logout", headers=bearer(token)).status_code == 200
        login = client.post("/patients/login", json={k: records[0][k] for k in ("email", "password")})
        assert login.status_code == 200
        # Only expire sessions in the isolated demo database for the new account.
        from patient_accounts import PatientAccount
        with client.app.state.patient_session_factory() as session:
            account = session.scalar(select(PatientAccount).where(PatientAccount.email == records[0]["email"]))
            rows = session.scalars(select(PatientSession).where(PatientSession.account_id == account.id)).all()
            for row in rows:
                row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
            session.commit()
        assert client.get("/patients/me", headers=bearer(login.json()["access_token"])).status_code == 401

    print("DEMO_AUTH_ISOLATION_EXPIRY_PASS")
    print(json.dumps(records, indent=2))


if __name__ == "__main__":
    main()
