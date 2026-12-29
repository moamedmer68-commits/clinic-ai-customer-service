"""Migration 012_ground_clinic_reception, 013 coordination, forced RLS, default-off & log redaction."""

from __future__ import annotations

import logging
from pathlib import Path
from uuid import uuid4

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from clinic_platform.assistant.routes import AssistantAccessFilter
from main import create_app
from tests.ground_clinic_reception.conftest import migrate


TABLES = (
    "receptionist_configs",
    "knowledge_bases",
    "knowledge_documents",
    "knowledge_chunks",
    "conversations",
    "messages",
    "pending_actions",
    "ai_usage",
)


def test_single_alembic_head_and_013_coordination_guards():
    cfg = Config()
    cfg.set_main_option("script_location", "migrations")
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert len(heads) == 1
    rev = script.get_revision("012_ground_clinic_reception")
    assert rev.down_revision == "011_govern_support_cases"

    # Verify parallel-013 coordination guards exist in BOTH upgrade and downgrade SQL.
    up_sql = Path("migrations/versions/012_ground_clinic_reception.sql").read_text(encoding="utf-8")
    down_sql = Path("migrations/versions/012_ground_clinic_reception_downgrade.sql").read_text(encoding="utf-8")
    for sql in (up_sql, down_sql):
        assert "support_grants" in sql
        assert "'support_case_create'" in sql
        assert "'support_flag_update'" in sql
        assert "'support_health_read'" in sql
        assert "'operational_alert'" in sql
    assert "'assistant_action_decision'" in up_sql
    assert "'assistant_conversation_delete'" in up_sql
    assert "'pending_action'" in up_sql
    assert "double precision[]" in up_sql
    assert "USING gin (search_tsv)" in up_sql


def test_forced_rls_runtime_denial_and_guarded_downgrade(identity_postgres):
    migrate(identity_postgres, "upgrade", "012_ground_clinic_reception")

    with identity_postgres.writer.begin() as db:
        for table in TABLES:
            row = db.execute(
                text(
                    "SELECT relrowsecurity, relforcerowsecurity "
                    "FROM pg_class WHERE oid = to_regclass(:t)"
                ),
                {"t": table},
            ).one()
            assert row.relrowsecurity is True, table
            assert row.relforcerowsecurity is True, table

        # Verify ai_usage schema contains ZERO patient/user/conversation/prompt columns!
        ai_cols = set(
            db.scalars(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = current_schema() AND table_name = 'ai_usage'"
                )
            )
        )
        assert not (ai_cols & {"patient_id", "user_id", "conversation_id", "prompt", "body", "messages"})

    # Non-owner runtime role must have ZERO direct SELECT privileges on any 014 table.
    for table in TABLES:
        with pytest.raises(DBAPIError):
            with identity_postgres.runtime.begin() as db:
                db.execute(text(f"SELECT count(*) FROM {table}"))

    # Removing the assistant must preserve valid support governance evidence.
    with identity_postgres.writer.begin() as db:
        db.execute(text(
            "INSERT INTO audit_logs (request_id, action, resource_type, result, reason_code) "
            "VALUES ('req-013-survives', 'support_case_read', 'support_ticket', 'deny', 'unauthorized')"
        ))
    migrate(identity_postgres, "downgrade", "011_govern_support_cases")
    with identity_postgres.writer.begin() as db:
        assert db.scalar(text("SELECT count(*) FROM audit_logs WHERE request_id = 'req-013-survives'")) == 1
        assert db.scalar(text("SELECT to_regclass('support_grants')")) is not None
    migrate(identity_postgres, "upgrade", "012_ground_clinic_reception")

    # Guarded downgrade refuses removal of 014 evidence while 013 remains valid.
    with identity_postgres.writer.begin() as db:
        db.execute(text(
            "INSERT INTO audit_logs (request_id, action, resource_type, result, reason_code) "
            "VALUES ('req-014-guard', 'assistant_config_read', 'receptionist_config', 'deny', 'unauthorized')"
        ))
    with pytest.raises(RuntimeError, match="assistant"):
        migrate(identity_postgres, "downgrade", "011_govern_support_cases")


def test_clean_migration_round_trip(identity_postgres):
    migrate(identity_postgres, "upgrade", "012_ground_clinic_reception")
    migrate(identity_postgres, "downgrade", "010_run_clinic_shift")
    with identity_postgres.writer.begin() as db:
        for table in TABLES:
            assert db.scalar(text("SELECT to_regclass(:t)"), {"t": table}) is None
    migrate(identity_postgres, "upgrade", "012_ground_clinic_reception")


def test_default_off_omission_and_access_log_redaction(monkeypatch):
    monkeypatch.delenv("AI_RECEPTIONIST_ENABLED", raising=False)
    monkeypatch.setenv("PATIENT_PORTAL_ENABLED", "true")
    monkeypatch.setenv("BOOKING_AUTHORITY_ENABLED", "true")
    monkeypatch.setenv("DOCTOR_INVENTORY_ENABLED", "true")
    monkeypatch.setenv("CLINIC_DIRECTORY_ENABLED", "true")
    monkeypatch.setenv("ACCOUNT_LIFECYCLE_ENABLED", "true")

    app = create_app()
    c, b, conv, act, doc = uuid4(), uuid4(), uuid4(), uuid4(), uuid4()
    with TestClient(app) as client:
        assert app.state.grounded_reception is None
        for path in (
            f"/api/v1/clinics/{c}/receptionist",
            f"/api/v1/clinics/{c}/knowledge",
            f"/api/v1/clinics/{c}/conversations",
            f"/api/v1/clinics/{c}/handoffs",
            "/api/v1/me/conversations",
        ):
            res = client.get(path)
            assert res.status_code == 404, (path, res.status_code)

    # Access log filter redacts clinic, branch, conversation, action, document IDs and query strings.
    filt = AssistantAccessFilter()
    cases = [
        (f"/api/v1/clinics/{c}/conversations/{conv}/messages?q=secret", "/api/v1/clinics/{id}/conversations/{id}/messages"),
        (f"/api/v1/clinics/{c}/branches/{b}/actions/{act}/decision?tok=abc", "/api/v1/clinics/{id}/branches/{id}/actions/{id}/decision"),
        (f"/api/v1/clinics/{c}/knowledge/{doc}/publish?note=priv", "/api/v1/clinics/{id}/knowledge/{id}/publish"),
        (f"/api/v1/clinics/{c}/conversations/{conv}/handoff", "/api/v1/clinics/{id}/conversations/{id}/handoff"),
        ("/api/v1/me/conversations?clinic_id=123", "/api/v1/me/conversations"),
    ]
    for raw_path, expected in cases:
        rec = logging.LogRecord(
            name="uvicorn.access",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg='%s - "%s %s HTTP/%s" %s',
            args=("127.0.0.1:1234", "POST", raw_path, "1.1", 200),
            exc_info=None,
        )
        assert filt.filter(rec) is True
        assert rec.args[2] == expected
        for forbidden in (str(c), str(conv), str(act), str(doc), "secret", "tok=abc"):
            assert forbidden not in str(rec.args)
