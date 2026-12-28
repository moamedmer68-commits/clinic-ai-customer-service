"""Feature 004 reuses the directory and the Feature 003 staff identity."""

from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from clinic_platform.identity.crypto import token_digest
from clinic_platform.identity.sessions import SESSION_COOKIE
from tests.tenancy.conftest import directory, directory_postgres  # noqa: F401

ORIGIN = "https://app.caredesk.example"
WORKPLACES = "/api/v1/me/workplaces"


def issue_synthetic_cookie(directory, *, audience="staff", mfa=True):
    """Seed a session of the same shape as Feature 003 issues after verification."""
    cookie = f"directory-{uuid4().hex}"
    with directory.postgres.writer.begin() as db:
        db.execute(text("UPDATE users SET audience = 'staff' WHERE id = :id"),
                   {"id": directory.receptionist.actor_id})
        db.execute(text("""
            INSERT INTO sessions (user_id, token_digest, auth_version, audience, mfa_at, last_seen_at, expires_at)
            VALUES (:actor, :digest, 1, :audience, CASE WHEN :mfa THEN clock_timestamp() END,
                    clock_timestamp(), clock_timestamp() + interval '1 hour')
        """), {"actor": directory.receptionist.actor_id, "digest": token_digest(cookie),
               "audience": audience, "mfa": mfa})
    return cookie


def configure_directory(monkeypatch, directory, *, grants_enabled):
    target = directory.postgres
    legacy_url = target.migration.url.update_query_dict({
        "options": f"-c search_path={target.schema},pg_catalog",
    })
    runtime_url = target.runtime.url.render_as_string(hide_password=False)
    monkeypatch.setenv("PATIENT_DATABASE_URL", legacy_url.render_as_string(hide_password=False))
    monkeypatch.setenv("WORKPLACE_DATABASE_URL", runtime_url)
    monkeypatch.setenv("WORKPLACE_DATABASE_SCHEMA", target.schema)
    monkeypatch.setenv("WORKPLACE_CURSOR_KEY", uuid4().hex)
    monkeypatch.setenv("WORKPLACE_DIRECTORY_ENABLED", "true")
    monkeypatch.setenv("WORKPLACE_GRANTS_ENABLED", str(grants_enabled).lower())
    monkeypatch.setenv("ACCOUNT_LIFECYCLE_ENABLED", "true")
    monkeypatch.setenv("ACCOUNT_DATABASE_URL", runtime_url)
    monkeypatch.setenv("ACCOUNT_DATABASE_SCHEMA", target.schema)
    monkeypatch.setenv("STAFF_AUTH_MODE", "named")
    monkeypatch.setenv("API_ACCESS_TOKEN", "synthetic_execute_key")


def test_legacy_directory_still_works_when_grants_are_disabled(directory, monkeypatch):
    from main import create_app

    configure_directory(monkeypatch, directory, grants_enabled=False)
    cookie = issue_synthetic_cookie(directory)
    with TestClient(create_app(), base_url=ORIGIN) as client:
        legacy = client.get(WORKPLACES, headers={"Authorization": f"Bearer {directory.receptionist_token}"})
        assert legacy.status_code == 200
        client.cookies.set(SESSION_COOKIE, cookie)
        assert client.get(WORKPLACES).status_code == 401
        assert client.post("/api/v1/invitations/preview", json={"proof": "a" * 43}).status_code == 404
        assert client.get(f"/api/v1/clinics/{directory.clinic_a}/members").status_code == 404


def test_verified_staff_cookie_shares_legacy_scope_and_revocation(directory, monkeypatch):
    from main import create_app

    configure_directory(monkeypatch, directory, grants_enabled=True)
    cookie = issue_synthetic_cookie(directory)
    legacy_headers = {"Authorization": f"Bearer {directory.receptionist_token}"}
    roster = f"/api/v1/clinics/{directory.clinic_a}/branches/{directory.a_east}/roster"
    west_roster = f"/api/v1/clinics/{directory.clinic_a}/branches/{directory.a_west}/roster"
    with TestClient(create_app(), base_url=ORIGIN) as client:
        legacy = client.get(WORKPLACES, headers=legacy_headers)
        assert legacy.status_code == 200
        client.cookies.set(SESSION_COOKIE, cookie)
        staff = client.get(WORKPLACES)
        assert staff.status_code == 200
        assert staff.json()["items"] == legacy.json()["items"]
        assert client.get(roster).status_code == 200
        assert client.get(west_roster).status_code == 404
        assert client.get(WORKPLACES, headers=legacy_headers).status_code == 401
        assert client.get(WORKPLACES, headers={"Authorization": "Basic rejected"}).status_code == 401
        with directory.postgres.writer.begin() as db:
            db.execute(text("UPDATE user_roles SET revoked_at = clock_timestamp() WHERE id = :id"),
                       {"id": directory.receptionist_grant})
        assert client.get(roster).status_code == 404
        assert client.get(WORKPLACES).json()["items"] == []


def test_directory_requires_staff_audience_and_completed_mfa(directory, monkeypatch):
    from main import create_app

    configure_directory(monkeypatch, directory, grants_enabled=True)
    cookies = (
        issue_synthetic_cookie(directory, audience="patient"),
        issue_synthetic_cookie(directory, audience="platform"),
        issue_synthetic_cookie(directory, mfa=False),
    )
    with TestClient(create_app(), base_url=ORIGIN) as client:
        for cookie in cookies:
            client.cookies.set(SESSION_COOKIE, cookie)
            denied = client.get(WORKPLACES)
            assert denied.status_code == 401
            assert "items" not in denied.json()
