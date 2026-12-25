from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from main import create_app
from support import handoff as handoff_module
from support.handoff_notifier import notify_handoff_created
from support.recovery_delivery import build_recovery_notifier


def test_handoff_notifier_disabled_and_local_outbox(monkeypatch, tmp_path):
    monkeypatch.setenv("HANDOFF_NOTIFICATION_MODE", "disabled")
    assert notify_handoff_created({"case_id": "HND-1", "status": "pending", "trigger": "human_requested"}) is False

    outbox = tmp_path / "handoff_outbox.jsonl"
    monkeypatch.setenv("HANDOFF_NOTIFICATION_MODE", "local_outbox")
    monkeypatch.setenv("HANDOFF_OUTBOX_PATH", str(outbox))
    monkeypatch.setenv("HANDOFF_DATABASE_URL", f"sqlite:///{(tmp_path / 'h.sqlite3').as_posix()}")

    case = handoff_module.create_handoff_case(
        [{"role": "human", "content": "Call me at 01012345678 or test@example.com"}],
        "human_requested",
    )
    lines = outbox.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    event = json.loads(lines[0])
    assert event["case_id"] == case["case_id"]
    assert event["status"] == "pending"
    assert event["trigger"] == "human_requested"
    # Privacy minimization: raw summary/PII is never pushed in notifications.
    assert "summary" not in event
    assert "01012345678" not in lines[0]
    assert "test@example.com" not in lines[0]


def test_recovery_delivery_local_outbox_end_to_end(monkeypatch, tmp_path):
    monkeypatch.setenv("PASSWORD_RESET_DELIVERY_MODE", "disabled")
    assert build_recovery_notifier() is None

    outbox = tmp_path / "reset_outbox.jsonl"
    monkeypatch.setenv("PASSWORD_RESET_DELIVERY_MODE", "local_outbox")
    monkeypatch.setenv("PASSWORD_RESET_OUTBOX_PATH", str(outbox))
    monkeypatch.setenv("API_ACCESS_TOKEN", "test-service-token")
    monkeypatch.setenv("PATIENT_AUTH_REQUIRED", "true")
    monkeypatch.setenv("PATIENT_DATABASE_URL", f"sqlite:///{(tmp_path / 'p.sqlite3').as_posix()}")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with TestClient(create_app()) as client:
        reg = client.post("/patients/register", json={
            "full_name": "Demo Recovery User",
            "email": "demo-recovery@example.test",
            "password": "Old-demo-password-123",
        })
        assert reg.status_code == 201

        req = client.post("/patients/password-reset/request", json={"email": "demo-recovery@example.test"})
        assert req.status_code == 202
        entry = json.loads(outbox.read_text(encoding="utf-8").splitlines()[0])
        assert entry["synthetic_local_only"] is True
        assert entry["email"] == "demo-recovery@example.test"

        confirm = client.post("/patients/password-reset/confirm", json={
            "token": entry["token"],
            "new_password": "New-demo-password-456",
        })
        assert confirm.status_code == 200

        login = client.post("/patients/login", json={
            "email": "demo-recovery@example.test",
            "password": "New-demo-password-456",
        })
        assert login.status_code == 200


def test_synthetic_phase25_demo_data_kit_present():
    demo_dir = Path(__file__).resolve().parents[1] / "deployment" / "demo_data"
    faq = json.loads((demo_dir / "clinic_faq_phase25.json").read_text(encoding="utf-8"))
    assert len(faq) >= 30
    csv_lines = (demo_dir / "doctor_availability_phase25.csv").read_text(encoding="utf-8").splitlines()
    assert len(csv_lines) > 2000
