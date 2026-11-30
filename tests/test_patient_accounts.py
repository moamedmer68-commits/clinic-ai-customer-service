from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select

from main import create_app
from patient_accounts import PatientAccount, PatientSession


PASSWORD = "A-long-test-password-123"


def _client(monkeypatch, tmp_path):
    monkeypatch.setenv("API_ACCESS_TOKEN", "test-service-token")
    monkeypatch.setenv("STAFF_REVIEW_TOKEN", "test-staff-review-token")
    monkeypatch.setenv("PATIENT_AUTH_REQUIRED", "true")
    monkeypatch.setenv("PATIENT_DATABASE_URL", f"sqlite:///{(tmp_path / 'patients.sqlite3').as_posix()}")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    return TestClient(create_app())


def _register(client, email="patient@example.test"):
    return client.post("/patients/register", json={
        "full_name": "Test Patient",
        "email": email,
        "phone": "+201000000000",
        "password": PASSWORD,
    })


def _account_id(client, email="patient@example.test"):
    factory = client.app.state.patient_session_factory
    with factory() as db:
        account = db.scalar(select(PatientAccount).where(PatientAccount.email == email))
        assert account is not None
        return account.id


def _patient_headers(token):
    return {"Authorization": f"Bearer {token}"}


def test_self_registration_creates_patient_id_and_authenticated_session(monkeypatch, tmp_path):
    with _client(monkeypatch, tmp_path) as client:
        registered = _register(client)
        assert registered.status_code == 201
        payload = registered.json()
        assert payload["status"] == "approved"
        assert payload["token_type"] == "bearer"
        assert payload["expires_in"] == 43200
        assert payload["access_token"]
        patient = payload["patient"]
        assert patient["status"] == "approved"
        assert patient["patient_id"].isdigit() and len(patient["patient_id"]) == 8

        # Registration signs the patient in immediately; no staff-review step is involved.
        me = client.get("/patients/me", headers=_patient_headers(payload["access_token"]))
        assert me.status_code == 200
        assert me.json()["patient"] == patient

        pending = client.get(
            "/staff/pending-registrations",
            headers={"X-Staff-Review-Key": "test-staff-review-token"},
        )
        assert pending.status_code == 200
        assert pending.json()["items"] == []


def test_login_me_logout_and_revocation(monkeypatch, tmp_path):
    with _client(monkeypatch, tmp_path) as client:
        registered = _register(client)
        assert registered.status_code == 201

        login = client.post("/patients/login", json={
            "email": "patient@example.test",
            "password": PASSWORD,
        })
        assert login.status_code == 200
        token = login.json()["access_token"]
        assert token and login.json()["patient"]["patient_id"] == registered.json()["patient"]["patient_id"]

        headers = _patient_headers(token)
        me = client.get("/patients/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["patient"]["patient_id"] == login.json()["patient"]["patient_id"]

        logout = client.post("/patients/logout", headers=headers)
        assert logout.status_code == 200
        assert client.get("/patients/me", headers=headers).status_code == 401


def test_duplicate_registration_and_legacy_staff_review_authorization(monkeypatch, tmp_path):
    with _client(monkeypatch, tmp_path) as client:
        assert _register(client).status_code == 201
        assert _register(client).status_code == 409

        assert client.get("/staff/pending-registrations").status_code == 401
        assert client.get(
            "/staff/pending-registrations",
            headers={"X-Staff-Review-Key": "test-staff-review-token"},
        ).json()["items"] == []
        assert client.post(
            "/staff/registrations/1/approve",
            headers={"X-Staff-Review-Key": "wrong"},
        ).status_code == 401


def test_execute_requires_authenticated_patient_and_rejects_identity_mismatch(monkeypatch, tmp_path):
    with _client(monkeypatch, tmp_path) as client:
        missing = client.post(
            "/execute",
            headers={"X-API-Key": "test-service-token"},
            json={"id_number": 1234567, "messages": "hello"},
        )
        assert missing.status_code == 401
        assert missing.json()["error"]["code"] == "unauthorized_patient"

        registered = _register(client)
        assert registered.status_code == 201
        token = registered.json()["access_token"]
        response = client.post(
            "/execute",
            headers={
                "X-API-Key": "test-service-token",
                "Authorization": f"Bearer {token}",
            },
            json={"id_number": 1234567, "messages": "hello"},
        )
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "patient_identity_mismatch"


def test_patient_execute_route_requires_bearer_without_exposing_service_token(monkeypatch, tmp_path):
    with _client(monkeypatch, tmp_path) as client:
        # This browser-facing route must remain patient-authenticated even if
        # the legacy service route is configured for local unauthenticated tests.
        monkeypatch.setenv("PATIENT_AUTH_REQUIRED", "false")
        missing = client.post(
            "/patient/execute",
            json={"id_number": 1234567, "messages": "hello"},
        )
        assert missing.status_code == 401
        assert missing.json()["error"]["code"] == "unauthorized_patient"

        registered = _register(client)
        assert registered.status_code == 201
        patient = registered.json()["patient"]
        token = registered.json()["access_token"]
        headers = _patient_headers(token)

        mismatch = client.post(
            "/patient/execute",
            headers=headers,
            json={"id_number": 1234567, "messages": "hello"},
        )
        assert mismatch.status_code == 403
        assert mismatch.json()["error"]["code"] == "patient_identity_mismatch"

        # A matching patient session reaches the agent readiness check without
        # needing the service API token in the browser.
        unavailable = client.post(
            "/patient/execute",
            headers=headers,
            json={"id_number": int(patient["patient_id"]), "messages": "hello"},
        )
        assert unavailable.status_code == 503
        assert unavailable.json()["error"]["code"] == "service_unavailable"


def test_invalid_password_is_not_accepted(monkeypatch, tmp_path):
    with _client(monkeypatch, tmp_path) as client:
        assert _register(client).status_code == 201
        bad = client.post("/patients/login", json={
            "email": "patient@example.test",
            "password": "wrong-password",
        })
        assert bad.status_code == 401
        assert bad.json()["error"]["code"] == "invalid_credentials"


def test_expired_patient_session_is_rejected(monkeypatch, tmp_path):
    from datetime import datetime, timedelta, timezone

    with _client(monkeypatch, tmp_path) as client:
        registered = _register(client)
        assert registered.status_code == 201
        token = registered.json()["access_token"]

        factory = client.app.state.patient_session_factory
        with factory() as db:
            session_row = db.scalar(select(PatientSession))
            assert session_row is not None
            session_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
            db.commit()

        response = client.get("/patients/me", headers=_patient_headers(token))
        assert response.status_code == 401


def test_two_patients_cannot_use_each_others_ids_and_ids_are_unique(monkeypatch, tmp_path):
    with _client(monkeypatch, tmp_path) as client:
        first = _register(client, "one@example.test")
        second = _register(client, "two@example.test")
        assert first.status_code == second.status_code == 201

        patient_ids = [
            first.json()["patient"]["patient_id"],
            second.json()["patient"]["patient_id"],
        ]
        assert len(set(patient_ids)) == 2
        assert all(value.isdigit() and len(value) == 8 for value in patient_ids)

        tokens = [first.json()["access_token"], second.json()["access_token"]]
        for token, other_patient_id in (
            (tokens[0], patient_ids[1]),
            (tokens[1], patient_ids[0]),
        ):
            response = client.post(
                "/execute",
                headers={
                    "X-API-Key": "test-service-token",
                    "Authorization": f"Bearer {token}",
                },
                json={
                    "id_number": int(other_patient_id),
                    "messages": "hello",
                    "session_id": "shared-session-name",
                },
            )
            assert response.status_code == 403
            assert response.json()["error"]["code"] == "patient_identity_mismatch"


def test_conversation_checkpoint_keys_are_scoped_by_patient_even_for_same_session_id():
    from utils.session import make_thread_id

    shared_session_id = "a-session-id-that-is-not-a-secret"
    first = make_thread_id(12345678, shared_session_id)
    second = make_thread_id(87654321, shared_session_id)
    assert first != second
    assert len(first) == 64
    assert len(second) == 64


def test_staff_deactivation_revokes_all_patient_sessions(monkeypatch, tmp_path):
    with _client(monkeypatch, tmp_path) as client:
        assert _register(client).status_code == 201
        account_id = _account_id(client)

        login = client.post("/patients/login", json={
            "email": "patient@example.test",
            "password": PASSWORD,
        })
        assert login.status_code == 200
        token = login.json()["access_token"]
        headers = _patient_headers(token)
        assert client.get("/patients/me", headers=headers).status_code == 200

        denied = client.post(f"/staff/accounts/{account_id}/deactivate")
        assert denied.status_code == 401
        deactivated = client.post(
            f"/staff/accounts/{account_id}/deactivate",
            headers={"X-Staff-Review-Key": "test-staff-review-token"},
        )
        assert deactivated.status_code == 200
        assert deactivated.json()["patient"]["status"] == "deactivated"
        assert client.get("/patients/me", headers=headers).status_code == 401
        assert client.post("/patients/login", json={
            "email": "patient@example.test",
            "password": PASSWORD,
        }).status_code == 403


def test_deactivate_missing_account_returns_not_found(monkeypatch, tmp_path):
    with _client(monkeypatch, tmp_path) as client:
        response = client.post(
            "/staff/accounts/999999/deactivate",
            headers={"X-Staff-Review-Key": "test-staff-review-token"},
        )
        assert response.status_code == 404


def test_login_throttle_locks_after_five_bad_passwords_and_audit_is_minimal(monkeypatch, tmp_path):
    from security_controls import SecurityAuditEvent

    with _client(monkeypatch, tmp_path) as client:
        assert _register(client).status_code == 201

        for _ in range(5):
            response = client.post("/patients/login", json={
                "email": "patient@example.test",
                "password": "incorrect-password",
            })
            assert response.status_code == 401

        blocked = client.post("/patients/login", json={
            "email": "patient@example.test",
            "password": PASSWORD,
        })
        assert blocked.status_code == 429
        assert blocked.json()["error"]["code"] == "login_temporarily_locked"

        factory = client.app.state.security_session_factory
        with factory() as db:
            events = db.scalars(select(SecurityAuditEvent)).all()
            assert any(event.event_type == "login_failed" for event in events)
            assert any(event.event_type == "login_throttled" for event in events)
            assert all(not hasattr(event, "email") for event in events)
            assert all(not hasattr(event, "token") for event in events)


def test_successful_login_clears_failed_attempts(monkeypatch, tmp_path):
    from security_controls import LoginThrottle

    with _client(monkeypatch, tmp_path) as client:
        assert _register(client).status_code == 201

        for _ in range(2):
            assert client.post("/patients/login", json={
                "email": "patient@example.test",
                "password": "incorrect-password",
            }).status_code == 401

        success = client.post("/patients/login", json={
            "email": "patient@example.test",
            "password": PASSWORD,
        })
        assert success.status_code == 200

        with client.app.state.security_session_factory() as db:
            assert db.scalar(select(LoginThrottle)) is None
