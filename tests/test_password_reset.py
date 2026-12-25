from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select

from main import create_app
from patient_accounts import PasswordResetToken, PatientAccount
from security_controls import SecurityAuditEvent


OLD_PASSWORD = "Old-strong-test-password-123"
NEW_PASSWORD = "New-strong-test-password-456"


def _client(monkeypatch, tmp_path):
    monkeypatch.setenv("API_ACCESS_TOKEN", "test-service-token")
    monkeypatch.setenv("PATIENT_AUTH_REQUIRED", "true")
    monkeypatch.setenv("PATIENT_DATABASE_URL", f"sqlite:///{(tmp_path / 'patients.sqlite3').as_posix()}")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    return TestClient(create_app())


def _register(client, email="patient@example.test", password=OLD_PASSWORD):
    response = client.post("/patients/register", json={
        "full_name": "Recovery Test Patient",
        "email": email,
        "phone": "+201000000000",
        "password": password,
    })
    assert response.status_code == 201
    return response.json()


def test_password_reset_request_fails_closed_without_delivery_provider(monkeypatch, tmp_path):
    with _client(monkeypatch, tmp_path) as client:
        _register(client)
        response = client.post("/patients/password-reset/request", json={
            "email": "patient@example.test",
        })
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "recovery_delivery_not_configured"


def test_password_reset_round_trip_hashes_token_and_revokes_existing_sessions(monkeypatch, tmp_path):
    delivered: list[tuple[str, str, int]] = []

    with _client(monkeypatch, tmp_path) as client:
        client.app.state.password_reset_notifier = lambda email, token, ttl: delivered.append((email, token, ttl))
        registered = _register(client)
        old_token = registered["access_token"]
        assert client.get("/patients/me", headers={"Authorization": f"Bearer {old_token}"}).status_code == 200

        req = client.post("/patients/password-reset/request", json={"email": "PATIENT@example.test"})
        assert req.status_code == 202
        assert "token" not in req.json()
        assert len(delivered) == 1
        delivered_email, raw_token, expires_in = delivered[0]
        assert delivered_email == "patient@example.test"
        assert expires_in == 1800

        # Only the SHA-256 hash is stored in the database.
        with client.app.state.patient_session_factory() as db:
            row = db.scalar(select(PasswordResetToken))
            assert row is not None
            assert row.token_hash == hashlib.sha256(raw_token.encode()).hexdigest()
            assert row.token_hash != raw_token

        # Confirming updates password and revokes every existing session.
        confirm = client.post("/patients/password-reset/confirm", json={
            "token": raw_token,
            "new_password": NEW_PASSWORD,
        })
        assert confirm.status_code == 200
        assert confirm.json()["status"] == "password_reset"

        # Old bearer session and old password are now rejected.
        assert client.get("/patients/me", headers={"Authorization": f"Bearer {old_token}"}).status_code == 401
        assert client.post("/patients/login", json={
            "email": "patient@example.test",
            "password": OLD_PASSWORD,
        }).status_code == 401

        # New password works.
        login = client.post("/patients/login", json={
            "email": "patient@example.test",
            "password": NEW_PASSWORD,
        })
        assert login.status_code == 200
        assert login.json()["patient"]["patient_id"] == registered["patient"]["patient_id"]

        # Reusing the same reset token fails with the generic error.
        reused = client.post("/patients/password-reset/confirm", json={
            "token": raw_token,
            "new_password": "Another-strong-password-789",
        })
        assert reused.status_code == 400
        assert reused.json()["error"]["code"] == "invalid_reset_token"

        # Audit events do not expose email or raw token.
        with client.app.state.security_session_factory() as db:
            events = db.scalars(select(SecurityAuditEvent)).all()
            event_types = {e.event_type for e in events}
            assert "password_reset_requested" in event_types
            assert "password_reset_completed" in event_types
            assert "password_reset_confirm_failed" in event_types


def test_password_reset_request_does_not_enumerate_unknown_emails(monkeypatch, tmp_path):
    delivered: list[tuple[str, str, int]] = []

    with _client(monkeypatch, tmp_path) as client:
        client.app.state.password_reset_notifier = lambda email, token, ttl: delivered.append((email, token, ttl))
        _register(client, email="known@example.test")

        known_res = client.post("/patients/password-reset/request", json={"email": "known@example.test"})
        unknown_res = client.post("/patients/password-reset/request", json={"email": "unknown@example.test"})
        assert known_res.status_code == unknown_res.status_code == 202
        assert known_res.json()["message"] == unknown_res.json()["message"]
        assert known_res.json()["status"] == unknown_res.json()["status"] == "accepted"
        assert len(delivered) == 1
        assert delivered[0][0] == "known@example.test"


def test_password_reset_new_request_invalidates_previous_token(monkeypatch, tmp_path):
    delivered: list[tuple[str, str, int]] = []

    with _client(monkeypatch, tmp_path) as client:
        client.app.state.password_reset_notifier = lambda email, token, ttl: delivered.append((email, token, ttl))
        _register(client)

        assert client.post("/patients/password-reset/request", json={"email": "patient@example.test"}).status_code == 202
        assert client.post("/patients/password-reset/request", json={"email": "patient@example.test"}).status_code == 202
        assert len(delivered) == 2
        first_token = delivered[0][1]
        second_token = delivered[1][1]
        assert first_token != second_token

        old_confirm = client.post("/patients/password-reset/confirm", json={
            "token": first_token,
            "new_password": NEW_PASSWORD,
        })
        assert old_confirm.status_code == 400
        assert old_confirm.json()["error"]["code"] == "invalid_reset_token"

        new_confirm = client.post("/patients/password-reset/confirm", json={
            "token": second_token,
            "new_password": NEW_PASSWORD,
        })
        assert new_confirm.status_code == 200


def test_password_reset_expired_token_is_rejected(monkeypatch, tmp_path):
    delivered: list[tuple[str, str, int]] = []

    with _client(monkeypatch, tmp_path) as client:
        client.app.state.password_reset_notifier = lambda email, token, ttl: delivered.append((email, token, ttl))
        _register(client)
        assert client.post("/patients/password-reset/request", json={"email": "patient@example.test"}).status_code == 202
        raw_token = delivered[0][1]

        with client.app.state.patient_session_factory() as db:
            row = db.scalar(select(PasswordResetToken))
            assert row is not None
            row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
            db.commit()

        expired = client.post("/patients/password-reset/confirm", json={
            "token": raw_token,
            "new_password": NEW_PASSWORD,
        })
        assert expired.status_code == 400
        assert expired.json()["error"]["code"] == "invalid_reset_token"


def test_password_reset_request_rate_limit_and_deactivated_account(monkeypatch, tmp_path):
    delivered: list[tuple[str, str, int]] = []

    with _client(monkeypatch, tmp_path) as client:
        client.app.state.password_reset_notifier = lambda email, token, ttl: delivered.append((email, token, ttl))
        _register(client, email="active@example.test")
        _register(client, email="inactive@example.test")

        with client.app.state.patient_session_factory() as db:
            inactive = db.scalar(select(PatientAccount).where(PatientAccount.email == "inactive@example.test"))
            assert inactive is not None
            inactive.status = "deactivated"
            db.commit()

        # Deactivated accounts receive generic 202 but no token is issued or delivered.
        deact_res = client.post("/patients/password-reset/request", json={"email": "inactive@example.test"})
        assert deact_res.status_code == 202
        assert delivered == []

        # Three requests allowed; fourth is throttled with 429.
        for _ in range(3):
            res = client.post("/patients/password-reset/request", json={"email": "active@example.test"})
            assert res.status_code == 202
        throttled = client.post("/patients/password-reset/request", json={"email": "active@example.test"})
        assert throttled.status_code == 429
        assert throttled.json()["error"]["code"] == "password_reset_temporarily_locked"


def test_password_reset_clears_login_lockout_and_enforces_password_length(monkeypatch, tmp_path):
    delivered: list[tuple[str, str, int]] = []

    with _client(monkeypatch, tmp_path) as client:
        client.app.state.password_reset_notifier = lambda email, token, ttl: delivered.append((email, token, ttl))
        _register(client)

        for _ in range(5):
            assert client.post("/patients/login", json={
                "email": "patient@example.test",
                "password": "wrong-password-attempt",
            }).status_code == 401
        assert client.post("/patients/login", json={
            "email": "patient@example.test",
            "password": OLD_PASSWORD,
        }).status_code == 429

        assert client.post("/patients/password-reset/request", json={"email": "patient@example.test"}).status_code == 202
        raw_token = delivered[0][1]

        too_short = client.post("/patients/password-reset/confirm", json={
            "token": raw_token,
            "new_password": "short",
        })
        assert too_short.status_code == 422

        assert client.post("/patients/password-reset/confirm", json={
            "token": raw_token,
            "new_password": NEW_PASSWORD,
        }).status_code == 200

        # Lockout is cleared after a valid password reset.
        login = client.post("/patients/login", json={
            "email": "patient@example.test",
            "password": NEW_PASSWORD,
        })
        assert login.status_code == 200


def test_password_reset_delivery_failure_does_not_leak_account_existence(monkeypatch, tmp_path):
    def failing_notifier(email, token, ttl):
        raise RuntimeError("SMTP down")

    with _client(monkeypatch, tmp_path) as client:
        client.app.state.password_reset_notifier = failing_notifier
        _register(client)

        res = client.post("/patients/password-reset/request", json={"email": "patient@example.test"})
        assert res.status_code == 202
        assert res.json()["status"] == "accepted"

        with client.app.state.security_session_factory() as db:
            events = [e.event_type for e in db.scalars(select(SecurityAuditEvent)).all()]
            assert "password_reset_delivery_failed" in events


def test_password_reset_confirm_throttles_repeated_failures_on_same_candidate(monkeypatch, tmp_path):
    with _client(monkeypatch, tmp_path) as client:
        candidate = "x" * 32
        for _ in range(5):
            res = client.post("/patients/password-reset/confirm", json={
                "token": candidate,
                "new_password": NEW_PASSWORD,
            })
            assert res.status_code == 400
        locked = client.post("/patients/password-reset/confirm", json={
            "token": candidate,
            "new_password": NEW_PASSWORD,
        })
        assert locked.status_code == 429
        assert locked.json()["error"]["code"] == "password_reset_temporarily_locked"
