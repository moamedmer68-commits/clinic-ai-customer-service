"""T09 & T15 synthetic isolation tests: replica revocation, mixed credentials, CSRF/Origin, audit outage, bilingual errors (T028)."""

from __future__ import annotations

from fastapi.testclient import TestClient
from psycopg import sql
from sqlalchemy import text

from clinic_platform.identity.sessions import SESSION_COOKIE, resolve_session
from tests.secure_account_lifecycle.conftest import TRUSTED_ORIGIN


def _headers(csrf: str | None = None, *, origin: str | None = TRUSTED_ORIGIN, lang: str = "en-EG") -> dict[str, str]:
    headers = {"Accept-Language": lang}
    if origin is not None:
        headers["Origin"] = origin
    if csrf:
        headers["X-CSRF-Token"] = csrf
    return headers


def test_t09_revocation_on_second_replica_and_mixed_credentials_rejected(identity_client, migrated_identity):
    reg = identity_client.post(
        "/api/v1/auth/register",
        headers=_headers(),
        json={
            "display_name": "T09 Subject",
            "email": "t09@example.invalid",
            "password": "synthetic-t09-pass-1",
            "accept_terms": True,
        },
    )
    assert reg.status_code == 201
    csrf = reg.json()["csrf_token"]
    cookie_val = identity_client.cookies.get(SESSION_COOKIE)
    assert cookie_val

    # Mixed credentials (cookie + Authorization bearer header) MUST fail closed (401).
    mixed = identity_client.get("/api/v1/me", headers={"Authorization": "Bearer legacy-token-value"})
    assert mixed.status_code == 401
    assert mixed.json()["error"]["code"] == "unauthorized"

    # Untrusted Origin or missing CSRF on mutating route MUST fail closed (403).
    bad_origin = identity_client.post("/api/v1/auth/logout", headers=_headers(csrf, origin="https://evil.example"))
    assert bad_origin.status_code == 403
    bad_csrf = identity_client.post("/api/v1/auth/logout", headers=_headers("wrong-csrf-token"))
    assert bad_csrf.status_code == 403

    # Untrusted override header rejected with 422.
    override = identity_client.get("/api/v1/me", headers={"X-User-Id": "00000000-0000-4000-8000-000000000001"})
    assert override.status_code == 422

    # Logout revokes session and second replica denies immediately.
    logout = identity_client.post("/api/v1/auth/logout", headers=_headers(csrf))
    assert logout.status_code == 204
    with migrated_identity.replica.begin() as replica_db:
        assert resolve_session(replica_db, cookie_val, touch=False) is None

    # Replaying old cookie after logout fails with bilingual Arabic error.
    replay_client = TestClient(identity_client.app, base_url=TRUSTED_ORIGIN)
    replay_client.cookies.set(SESSION_COOKIE, cookie_val)
    denied_ar = replay_client.get("/api/v1/me", headers=_headers(lang="ar-EG"))
    assert denied_ar.status_code == 401
    assert denied_ar.json()["error"]["code"] == "unauthorized"
    assert "تسجيل الدخول" in denied_ar.json()["error"]["message"]


def test_t15_throttle_lockout_and_audit_outage_fail_closed(identity_client, migrated_identity):
    reg = identity_client.post(
        "/api/v1/auth/register",
        headers=_headers(),
        json={
            "display_name": "T15 Subject",
            "email": "t15@example.invalid",
            "password": "synthetic-t15-pass-1",
            "phone": "+201099999999",
            "accept_terms": True,
        },
    )
    assert reg.status_code == 201

    # 5 failed logins lock the account bucket and return 429 with Retry-After in Arabic.
    anon = TestClient(identity_client.app, base_url=TRUSTED_ORIGIN)
    for _ in range(5):
        r = anon.post(
            "/api/v1/auth/login",
            headers=_headers(lang="ar-EG"),
            json={"email": "t15@example.invalid", "password": "wrong-password-123"},
        )
        assert r.status_code == 401
    locked = anon.post(
        "/api/v1/auth/login",
        headers=_headers(lang="ar-EG"),
        json={"email": "t15@example.invalid", "password": "synthetic-t15-pass-1"},
    )
    assert locked.status_code == 429
    assert locked.json()["error"]["code"] == "throttled"
    assert int(locked.headers["retry-after"]) >= 1
    assert "محاولات" in locked.json()["error"]["message"]

    # Audit outage fails closed (503) and discloses no profile data.
    with migrated_identity.writer.begin() as db:
        db.connection.driver_connection.execute(sql.SQL("REVOKE INSERT ON {}.audit_logs FROM {}").format(
            sql.Identifier(migrated_identity.schema), sql.Identifier(migrated_identity.runtime_role),
        ))
    outage = identity_client.get("/api/v1/me", headers=_headers(lang="en-EG"))
    assert outage.status_code == 503
    assert outage.json()["error"]["code"] == "unavailable"
    assert "t15@example.invalid" not in outage.text
    assert "T15 Subject" not in outage.text
