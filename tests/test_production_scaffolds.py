from __future__ import annotations

import json
import smtplib
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from deployment.init_postgres_stores import init_all_stores
from main import create_app
from support import recovery_delivery, staff_auth
from support.handoff_notifier import build_slack_payload, support_policy


def test_smtp_recovery_fails_closed_without_host_and_sends_with_mock(monkeypatch):
    monkeypatch.setenv("PASSWORD_RESET_DELIVERY_MODE", "smtp")
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.delenv("SMTP_FROM_EMAIL", raising=False)
    assert recovery_delivery.build_recovery_notifier() is None

    monkeypatch.setenv("SMTP_HOST", "smtp.example.invalid")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "noreply@example.invalid")
    monkeypatch.setenv("PASSWORD_RESET_URL_BASE", "https://clinic.example.invalid/reset")
    monkeypatch.setenv("SMTP_USE_TLS", "true")

    fake_server = MagicMock()
    fake_cm = MagicMock()
    fake_cm.__enter__.return_value = fake_server
    monkeypatch.setattr(smtplib, "SMTP", lambda host, port, timeout=10.0: fake_cm)

    notifier = recovery_delivery.build_recovery_notifier()
    assert notifier is not None
    notifier("patient@example.test", "tok-1234567890123456", 1800)

    fake_server.starttls.assert_called_once()
    fake_server.send_message.assert_called_once()
    sent_msg = fake_server.send_message.call_args.args[0]
    assert sent_msg["To"] == "patient@example.test"
    assert "token=tok-1234567890123456" in sent_msg.get_content()


def test_slack_payload_and_support_policy_are_privacy_minimized(monkeypatch):
    monkeypatch.delenv("SUPPORT_BUSINESS_HOURS", raising=False)
    monkeypatch.delenv("SUPPORT_SLA_MINUTES", raising=False)
    monkeypatch.delenv("SUPPORT_OWNER_TEAM", raising=False)
    assert support_policy()["sla_minutes"] is None
    assert support_policy()["business_hours"] is None

    monkeypatch.setenv("SUPPORT_BUSINESS_HOURS", "Sun-Thu 09:00-17:00")
    monkeypatch.setenv("SUPPORT_SLA_MINUTES", "30")
    monkeypatch.setenv("SUPPORT_OWNER_TEAM", "reception")
    payload = build_slack_payload({
        "case_id": "HND-20261225-ABCD",
        "status": "pending",
        "trigger": "human_requested",
        "summary": "SECRET patient@example.test 01012345678",
    })
    serialized = json.dumps(payload)
    assert "HND-20261225-ABCD" in serialized
    assert "reception" in serialized
    assert "30m" in serialized
    assert "patient@example.test" not in serialized
    assert "01012345678" not in serialized


def test_prometheus_metrics_requires_admin_role(monkeypatch, tmp_path):
    monkeypatch.setenv("STAFF_AUTH_MODE", "named")
    monkeypatch.setenv("API_ACCESS_TOKEN", "test-service-token")
    monkeypatch.setenv("PATIENT_DATABASE_URL", f"sqlite:///{(tmp_path / 'p.sqlite3').as_posix()}")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with TestClient(create_app()) as client:
        with client.app.state.security_session_factory() as db:
            staff_auth.provision(db, "viewer-user", "Viewer-pass-12345", "viewer")
            staff_auth.provision(db, "admin-user", "Admin-pass-123456", "admin")

        assert client.get("/staff/ops/metrics/prometheus").status_code == 401

        viewer_tok = client.post("/staff/login", json={"username": "viewer-user", "password": "Viewer-pass-12345"}).json()["access_token"]
        assert client.get("/staff/ops/metrics/prometheus", headers={"Authorization": f"Bearer {viewer_tok}"}).status_code == 403

        admin_tok = client.post("/staff/login", json={"username": "admin-user", "password": "Admin-pass-123456"}).json()["access_token"]
        res = client.get("/staff/ops/metrics/prometheus", headers={"Authorization": f"Bearer {admin_tok}"})
        assert res.status_code == 200
        assert "caredesk_uptime_seconds" in res.text
        assert "caredesk_http_responses_total" in res.text


def test_init_all_stores_is_idempotent(monkeypatch, tmp_path):
    monkeypatch.setenv("PATIENT_DATABASE_URL", f"sqlite:///{(tmp_path / 'p.sqlite3').as_posix()}")
    monkeypatch.setenv("APPOINTMENT_DATABASE_URL", f"sqlite:///{(tmp_path / 'a.sqlite3').as_posix()}")
    monkeypatch.setenv("PENDING_ACTION_DATABASE_URL", f"sqlite:///{(tmp_path / 'pa.sqlite3').as_posix()}")
    monkeypatch.setenv("HANDOFF_DATABASE_URL", f"sqlite:///{(tmp_path / 'h.sqlite3').as_posix()}")

    first = init_all_stores()
    second = init_all_stores()
    assert first == second
    assert all(v == "initialized" for v in second.values())
