from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from main import create_app
from patient_accounts import PasswordResetToken, PatientAccount
from security_controls import SecurityAuditEvent
from support import checkpointer as checkpointer_module
from support import handoff as handoff_module
from support import pending_actions as pending_module


PASSWORD = "Strong-lifecycle-password-123"


def _client(monkeypatch, tmp_path):
    monkeypatch.setenv("API_ACCESS_TOKEN", "test-service-token")
    monkeypatch.setenv("STAFF_REVIEW_TOKEN", "test-staff-review-token")
    monkeypatch.setenv("PATIENT_AUTH_REQUIRED", "true")
    monkeypatch.setenv("PATIENT_DATABASE_URL", f"sqlite:///{(tmp_path / 'patients.sqlite3').as_posix()}")
    monkeypatch.setenv("PENDING_ACTION_DATABASE_URL", f"sqlite:///{(tmp_path / 'pending.sqlite3').as_posix()}")
    monkeypatch.setenv("HANDOFF_DATABASE_URL", f"sqlite:///{(tmp_path / 'handoffs.sqlite3').as_posix()}")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    return TestClient(create_app())


def _register(client, email="life@example.test"):
    res = client.post("/patients/register", json={
        "full_name": "Lifecycle Patient",
        "email": email,
        "phone": "+201012345678",
        "password": PASSWORD,
    })
    assert res.status_code == 201
    return res.json()


def test_shared_url_backed_pending_actions_and_handoffs(monkeypatch, tmp_path):
    pending_url = f"sqlite:///{(tmp_path / 'shared_pending.sqlite3').as_posix()}"
    handoff_url = f"sqlite:///{(tmp_path / 'shared_handoffs.sqlite3').as_posix()}"
    monkeypatch.setenv("PENDING_ACTION_DATABASE_URL", pending_url)
    monkeypatch.setenv("HANDOFF_DATABASE_URL", handoff_url)

    action, created = pending_module.create_pending_action(
        "thread-shared-1",
        "book",
        {"doctor_name": "kevin anderson", "desired_date": "26-12-2026 10:00"},
    )
    assert created is True
    assert pending_module.get_pending_action("thread-shared-1")["action_id"] == action["action_id"]
    claimed = pending_module.claim_pending_action("thread-shared-1")
    assert claimed is not None
    assert pending_module.claim_pending_action("thread-shared-1") is None
    assert pending_module.finish_pending_action(claimed["action_id"], "executed", "Successfully done") is True

    case = handoff_module.create_handoff_case(
        [{"role": "human", "content": "Contact me at test@example.com"}],
        "human_requested",
        thread_ref="thread-shared-1",
    )
    fetched = handoff_module.get_handoff_case(case["case_id"])
    assert fetched is not None
    assert "[REDACTED_EMAIL]" in fetched["summary"]
    assert handoff_module.update_handoff_status(case["case_id"], "acknowledged") is True
    assert handoff_module.update_handoff_status(case["case_id"], "resolved") is True
    assert handoff_module.list_pending_handoffs() == []


def test_checkpointer_factory_uses_sqlite_and_validates_postgres_driver(monkeypatch, tmp_path):
    monkeypatch.delenv("CHECKPOINT_DATABASE_URL", raising=False)
    monkeypatch.setenv("CHECKPOINT_DB_PATH", str(tmp_path / "cp.sqlite3"))
    saver, close_fn = checkpointer_module.build_checkpointer()
    assert saver is not None
    close_fn()

    monkeypatch.setenv("CHECKPOINT_DATABASE_URL", "postgresql://user:pass@localhost:5432/caredesk")
    with pytest.raises(RuntimeError, match="langgraph-checkpoint-postgres"):
        checkpointer_module.build_checkpointer()


def test_patient_export_and_delete_anonymizes_pii_and_revokes_access(monkeypatch, tmp_path):
    delivered: list[tuple[str, str, int]] = []
    with _client(monkeypatch, tmp_path) as client:
        client.app.state.password_reset_notifier = lambda email, token, ttl: delivered.append((email, token, ttl))
        assert client.get("/patients/me/export").status_code == 401
        assert client.delete("/patients/me").status_code == 401

        registered = _register(client)
        token = registered["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Issue a reset token so deletion must invalidate it too.
        assert client.post("/patients/password-reset/request", json={"email": "life@example.test"}).status_code == 202
        reset_token = delivered[0][1]

        export_res = client.get("/patients/me/export", headers=headers)
        assert export_res.status_code == 200
        body = export_res.json()
        assert body["account"]["email"] == "life@example.test"
        assert body["account"]["patient_id"] == registered["patient"]["patient_id"]
        assert body["active_session_count"] >= 1
        assert "password_hash" not in body["account"]
        assert "password_salt" not in body["account"]

        del_res = client.delete("/patients/me", headers=headers)
        assert del_res.status_code == 200
        assert del_res.json()["status"] == "deleted"

        # Session, login, and outstanding reset token are all dead.
        assert client.get("/patients/me", headers=headers).status_code == 401
        assert client.post("/patients/login", json={"email": "life@example.test", "password": PASSWORD}).status_code == 401
        assert client.post("/patients/password-reset/confirm", json={
            "token": reset_token,
            "new_password": "Another-strong-password-999",
        }).status_code == 400

        with client.app.state.patient_session_factory() as db:
            acct = db.scalar(select(PatientAccount))
            assert acct is not None
            assert acct.status == "deleted"
            assert acct.full_name == "Deleted Patient"
            assert acct.email.endswith("@deleted.invalid")
            assert acct.phone is None
            rt = db.scalar(select(PasswordResetToken))
            assert rt is not None and rt.invalidated_at is not None


def test_retention_purge_removes_only_old_terminal_records(monkeypatch, tmp_path):
    monkeypatch.setenv("RETENTION_PENDING_ACTION_DAYS", "30")
    monkeypatch.setenv("RETENTION_HANDOFF_DAYS", "90")
    monkeypatch.setenv("RETENTION_AUDIT_DAYS", "365")

    with _client(monkeypatch, tmp_path) as client:
        # Unauthorized purge is rejected.
        assert client.post("/staff/ops/retention-purge").status_code == 401

        now = datetime.now(timezone.utc)
        old_epoch = int((now - timedelta(days=45)).timestamp())
        old_iso = (now - timedelta(days=120)).isoformat(timespec="seconds")

        # Seed one old executed pending action + one active pending action.
        a_old, _ = pending_module.create_pending_action(
            "t-old", "book", {"doctor_name": "kevin anderson", "desired_date": "26-12-2026 10:00"}
        )
        pending_module.claim_pending_action("t-old")
        pending_module.finish_pending_action(a_old["action_id"], "executed", "done")
        with pending_module._engine().begin() as conn:
            conn.execute(
                pending_module.pending_actions_table.update()
                .where(pending_module.pending_actions_table.c.action_id == a_old["action_id"])
                .values(created_at=old_epoch)
            )
        a_live, _ = pending_module.create_pending_action(
            "t-live", "book", {"doctor_name": "kevin anderson", "desired_date": "27-12-2026 10:00"}
        )

        # Seed one old resolved handoff + one open pending handoff.
        h_old = handoff_module.create_handoff_case([{"role": "human", "content": "old"}], "unresolved_faq")
        handoff_module.update_handoff_status(h_old["case_id"], "acknowledged")
        handoff_module.update_handoff_status(h_old["case_id"], "resolved")
        with handoff_module._engine().begin() as conn:
            conn.execute(
                handoff_module.handoff_cases.update()
                .where(handoff_module.handoff_cases.c.case_id == h_old["case_id"])
                .values(updated_at=old_iso)
            )
        h_live = handoff_module.create_handoff_case([{"role": "human", "content": "open"}], "human_requested")

        # Seed one old audit event.
        with client.app.state.security_session_factory() as db:
            db.add(SecurityAuditEvent(
                event_type="old_event",
                request_id="req-old",
                created_at=now - timedelta(days=400),
            ))
            db.commit()

        res = client.post(
            "/staff/ops/retention-purge",
            headers={"X-Staff-Review-Key": "test-staff-review-token"},
        )
        assert res.status_code == 200
        deleted = res.json()["deleted"]
        assert deleted["pending_actions_deleted"] == 1
        assert deleted["handoffs_deleted"] == 1
        assert deleted["audit_events_deleted"] == 1

        # Active records remain untouched.
        assert pending_module.get_pending_action("t-live")["action_id"] == a_live["action_id"]
        assert handoff_module.get_handoff_case(h_live["case_id"]) is not None
        assert handoff_module.get_handoff_case(h_old["case_id"]) is None
