"""Migration, single-head, forced-RLS, default-off, log redaction and downgrade-guard tests for Feature 010."""

from importlib import import_module
import logging
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from clinic_platform.patient_portal.routes import PatientPortalAccessFilter
from tests.secure_account_lifecycle.conftest import migrate


def test_default_off_omits_patient_portal_routes_and_keeps_009(monkeypatch):
    from main import create_app

    monkeypatch.setenv("ACCOUNT_LIFECYCLE_ENABLED", "true")
    monkeypatch.setenv("CLINIC_DIRECTORY_ENABLED", "true")
    monkeypatch.setenv("DOCTOR_INVENTORY_ENABLED", "true")
    monkeypatch.setenv("BOOKING_AUTHORITY_ENABLED", "true")
    monkeypatch.delenv("PATIENT_PORTAL_ENABLED", raising=False)
    paths = {route.path for route in create_app().routes}
    assert "/api/v1/me/appointments" not in paths
    assert "/api/v1/tickets" not in paths
    assert "/api/v1/operations/lookup" in paths


def test_patient_portal_access_log_redacts_ticket_identifiers_and_queries():
    for raw, expected in (
        ("/api/v1/tickets/11111111-1111-1111-1111-111111111111/replies?x=secret", "/api/v1/tickets/{id}/replies"),
        ("/api/v1/tickets/11111111-1111-1111-1111-111111111111/close", "/api/v1/tickets/{id}/close"),
        ("/api/v1/tickets/11111111-1111-1111-1111-111111111111", "/api/v1/tickets/{id}"),
        ("/api/v1/me/appointments?cursor=opaque-token", "/api/v1/me/appointments"),
    ):
        record = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d', (
            "127.0.0.1", "GET", raw, "1.1", 200,
        ), None)
        assert PatientPortalAccessFilter().filter(record)
        assert record.args[2] == expected
        assert "11111111" not in record.getMessage()
        assert "secret" not in record.getMessage()
        assert "opaque-token" not in record.getMessage()


def test_010_migration_single_head_forced_rls_and_guarded_downgrade(identity_postgres):
    target = identity_postgres
    root = Path(__file__).resolve().parents[2]
    cfg = Config()
    cfg.set_main_option("script_location", str(root / "migrations"))
    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == ["008_manage_patient_visits"]
    assert script.get_revision("008_manage_patient_visits").down_revision == "007_reserve_and_move_visits"

    rehearsal_cfg = Config()
    rehearsal_cfg.set_main_option("script_location", str(root / "deployment/rehearsal/alembic"))
    assert ScriptDirectory.from_config(rehearsal_cfg).get_heads() == ["004_privacy_restore"]

    revision = "008_manage_patient_visits"
    predecessor = "007_reserve_and_move_visits"
    migrate(target, "upgrade", revision)
    tables = import_module(f"migrations.versions.{revision}").TABLES

    with target.writer.connect() as db:
        forced = set(db.scalars(text("""
            SELECT relname FROM pg_class
            WHERE relnamespace = current_schema()::regnamespace
              AND relrowsecurity AND relforcerowsecurity
        """)))
        assert set(tables) <= forced

    for table in tables:
        with pytest.raises(DBAPIError), target.runtime.begin() as db:
            db.execute(text(f"SELECT * FROM {table}"))

    migrate(target, "downgrade", predecessor)
    with target.writer.connect() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == predecessor
        assert db.scalar(text("SELECT to_regclass('support_tickets')")) is None

    migrate(target, "upgrade", revision)
    with target.writer.begin() as db:
        uid = db.scalar(text("""
            INSERT INTO users (status, display_name, email, audience, verified_at)
            VALUES ('active', 'Ticket Guard', 'ticket-guard@example.invalid', 'patient', statement_timestamp())
            RETURNING id
        """))
        tid = db.scalar(text("""
            INSERT INTO support_tickets (opened_by, public_reference, kind, summary, status, due_at)
            VALUES (:uid, 'HD-1234567890', 'booking_issue', 'Guard test', 'acknowledged', clock_timestamp() + interval '1 day')
            RETURNING id
        """), {"uid": uid})
        # Verify append-only protection on ticket_replies.
        db.execute(text("""
            INSERT INTO ticket_replies (ticket_id, sequence, author_role, body, request_id)
            VALUES (:tid, 1, 'system', 'Auto ack', 'req-guard-1')
        """), {"tid": tid})
    with pytest.raises(DBAPIError), target.writer.begin() as db:
        db.execute(text("UPDATE ticket_replies SET body = 'tampered' WHERE sequence = 1"))

    with pytest.raises(RuntimeError, match="preserve committed support ticket evidence"):
        migrate(target, "downgrade", predecessor)
