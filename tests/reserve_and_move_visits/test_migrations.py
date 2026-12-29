"""Migration, single-head, forced-RLS, default-off, log redaction and downgrade-guard tests for Feature 009."""

from importlib import import_module
import logging
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from clinic_platform.booking.routes import BookingAccessFilter
from tests.secure_account_lifecycle.conftest import migrate


def test_default_off_omits_booking_routes_and_keeps_008(monkeypatch):
    from main import create_app

    monkeypatch.setenv("ACCOUNT_LIFECYCLE_ENABLED", "true")
    monkeypatch.setenv("CLINIC_DIRECTORY_ENABLED", "true")
    monkeypatch.setenv("DOCTOR_INVENTORY_ENABLED", "true")
    monkeypatch.delenv("BOOKING_AUTHORITY_ENABLED", raising=False)
    paths = {route.path for route in create_app().routes}
    assert "/api/v1/operations/lookup" not in paths
    assert not any("/appointments" in p or "/holds" in p or "/visits/" in p for p in paths)
    assert any(p.endswith("/slots") for p in paths)


def test_booking_access_log_redacts_identifiers():
    for raw, expected in (
        ("/api/v1/clinics/abc/branches/def/appointments/123/cancel?x=1", "/api/v1/clinics/{id}/branches/{id}/appointments/{id}/cancel"),
        ("/api/v1/visits/999", "/api/v1/visits/{id}"),
    ):
        record = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d', (
            "127.0.0.1", "POST", raw, "1.1", 200,
        ), None)
        assert BookingAccessFilter().filter(record)
        assert record.args[2] == expected
        assert "123" not in record.getMessage() and "999" not in record.getMessage()


def test_009_migration_single_head_forced_rls_and_guarded_downgrade(identity_postgres):
    target = identity_postgres
    root = Path(__file__).resolve().parents[2]
    cfg = Config()
    cfg.set_main_option("script_location", str(root / "migrations"))
    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == ["007_reserve_and_move_visits"]
    assert script.get_revision("007_reserve_and_move_visits").down_revision == "006_publish_doctor_inventory"

    rehearsal_cfg = Config()
    rehearsal_cfg.set_main_option("script_location", str(root / "deployment/rehearsal/alembic"))
    assert ScriptDirectory.from_config(rehearsal_cfg).get_heads() == ["004_privacy_restore"]

    revision = "007_reserve_and_move_visits"
    predecessor = "006_publish_doctor_inventory"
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
        assert db.scalar(text("SELECT to_regclass('appointments')")) is None

    migrate(target, "upgrade", revision)
    with target.writer.begin() as db:
        uid = db.scalar(text("""
            INSERT INTO users (status, display_name, email, audience, verified_at)
            VALUES ('active', 'Guard User', 'guard@example.invalid', 'patient', statement_timestamp()) RETURNING id
        """))
        db.execute(text("""
            INSERT INTO idempotency_keys (actor_id, operation, key_digest, request_digest, expires_at)
            VALUES (:uid, 'booking_create', repeat('a', 64), repeat('b', 64), clock_timestamp() + interval '1 hour')
        """), {"uid": uid})
    with pytest.raises(RuntimeError, match="preserve committed booking evidence"):
        migrate(target, "downgrade", predecessor)
