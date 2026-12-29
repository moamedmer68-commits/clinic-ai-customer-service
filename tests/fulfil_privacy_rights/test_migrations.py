"""Migration, single-head, forced-RLS, default-off, log redaction and downgrade-guard tests for Feature 011."""

from importlib import import_module
import logging
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from clinic_platform.privacy.routes import PrivacyAccessFilter
from tests.secure_account_lifecycle.conftest import migrate


def test_default_off_omits_privacy_routes_and_keeps_legacy_rights(monkeypatch):
    from main import create_app

    monkeypatch.setenv("ACCOUNT_LIFECYCLE_ENABLED", "true")
    monkeypatch.setenv("CLINIC_DIRECTORY_ENABLED", "true")
    monkeypatch.setenv("DOCTOR_INVENTORY_ENABLED", "true")
    monkeypatch.setenv("BOOKING_AUTHORITY_ENABLED", "true")
    monkeypatch.setenv("PATIENT_PORTAL_ENABLED", "true")
    monkeypatch.delenv("PRIVACY_RIGHTS_ENABLED", raising=False)
    paths = {route.path for route in create_app().routes}
    assert "/api/v1/me/privacy-requests" not in paths
    assert "/api/v1/me/consents" not in paths
    assert "/api/v1/files/{file_id}" not in paths
    assert "/api/v1/admin/privacy/requests" not in paths
    assert "/api/v1/admin/privacy/holds" not in paths
    # Legacy patient export & delete rights stay mounted during transition.
    assert "/patients/me/export" in paths
    assert "/patients/me" in paths


def test_privacy_access_log_redacts_identifiers_and_queries():
    for raw, expected in (
        ("/api/v1/me/privacy-requests/11111111-1111-1111-1111-111111111111?tok=secret", "/api/v1/me/privacy-requests/{id}"),
        ("/api/v1/me/privacy-requests/11111111-1111-1111-1111-111111111111/reissue?x=1", "/api/v1/me/privacy-requests/{id}/reissue"),
        ("/api/v1/files/22222222-2222-2222-2222-222222222222?token=abc", "/api/v1/files/{id}"),
        ("/api/v1/admin/privacy/33333333-3333-3333-3333-333333333333/decision", "/api/v1/admin/privacy/{id}/decision"),
        ("/api/v1/admin/privacy/holds/44444444-4444-4444-4444-444444444444/release", "/api/v1/admin/privacy/holds/{id}/release"),
        ("/api/v1/admin/privacy/audit?limit=50&secret=no", "/api/v1/admin/privacy/audit"),
    ):
        record = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d', (
            "127.0.0.1", "GET", raw, "1.1", 200,
        ), None)
        assert PrivacyAccessFilter().filter(record)
        assert record.args[2] == expected
        for forbidden in ("11111111", "22222222", "33333333", "44444444", "secret", "token=abc"):
            assert forbidden not in record.getMessage()


def test_011_migration_single_head_forced_rls_and_guarded_downgrade(identity_postgres):
    target = identity_postgres
    root = Path(__file__).resolve().parents[2]
    cfg = Config()
    cfg.set_main_option("script_location", str(root / "migrations"))
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert len(heads) == 1
    assert "009_fulfil_privacy_rights" in {rev.revision for rev in script.walk_revisions()}
    assert script.get_revision("009_fulfil_privacy_rights").down_revision == "008_manage_patient_visits"

    revision = "009_fulfil_privacy_rights"
    predecessor = "008_manage_patient_visits"
    migrate(target, "upgrade", revision)
    tables = import_module(f"migrations.versions.{revision}").TABLES
    assert set(tables) == {
        "privacy_requests",
        "legal_holds",
        "retention_rules",
        "privacy_tombstones",
        "privacy_erasure_ledger",
    }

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

    # Clean round-trip on empty 011 tables: 009 -> 008 -> 009.
    migrate(target, "downgrade", predecessor)
    with target.writer.connect() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == predecessor
        for table in tables:
            assert db.scalar(text(f"SELECT to_regclass('{table}')")) is None

    migrate(target, "upgrade", revision)
    with target.writer.begin() as db:
        uid = db.scalar(text("""
            INSERT INTO users (status, display_name, email, audience, verified_at)
            VALUES ('active', 'Privacy Guard', 'privacy-guard@example.invalid', 'patient', statement_timestamp())
            RETURNING id
        """))
        db.execute(text("""
            INSERT INTO privacy_requests (user_id, public_reference, kind, status, due_at)
            VALUES (:uid, 'PR-1234567890', 'export', 'submitted', clock_timestamp() + interval '30 days')
        """), {"uid": uid})

    with pytest.raises(RuntimeError, match="preserve committed privacy evidence"):
        migrate(target, "downgrade", predecessor)
