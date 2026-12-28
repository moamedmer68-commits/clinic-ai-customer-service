from fastapi.testclient import TestClient
from psycopg import sql

from tests.tenancy.test_workplaces import PATH, bearer


def test_flag_off_and_existing_auth_with_flag_on(directory, directory_client, monkeypatch):
    from main import create_app

    enabled = directory_client.app.openapi()
    monkeypatch.delenv("WORKPLACE_DIRECTORY_ENABLED")
    with TestClient(create_app()) as off:
        disabled = off.app.openapi()
        assert off.get(PATH).status_code == 404
    additions = enabled["paths"].keys() - disabled["paths"].keys()
    assert additions == {PATH, "/api/v1/clinics/{clinic_id}/branches/{branch_id}/roster"}
    assert all(enabled["paths"][path] == operation for path, operation in disabled["paths"].items())
    assert directory_client.post("/execute", json={}).status_code == 401
    assert directory_client.post("/staff/login", json={
        "username": "missing-synthetic-staff", "password": "synthetic-bad-password",
    }).status_code == 401
    assert directory_client.post("/patients/register", json={
        "full_name": "Synthetic Person", "email": "synthetic-person@example.test",
        "password": "synthetic-disposable-password",
    }).status_code == 201
    assert directory_client.get(PATH, headers=bearer(directory.receptionist_token)).status_code == 200


def test_runtime_privilege_withdrawal_fails_closed(directory, directory_client):
    headers = bearer(directory.receptionist_token)
    assert directory_client.get(PATH, headers=headers).status_code == 200
    target = directory.postgres
    with target.writer.begin() as db:
        db.connection.driver_connection.execute(sql.SQL("REVOKE USAGE ON SCHEMA {} FROM {}").format(
            sql.Identifier(target.schema), sql.Identifier(target.runtime_role),
        ))
    denied = directory_client.get(PATH, headers=headers)
    assert denied.status_code == 503
    assert "items" not in denied.json()
