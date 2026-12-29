"""Migration, single-head, forced-RLS, default-off, log redaction and guarded downgrade tests for Feature 018."""

from importlib import import_module
import logging
from pathlib import Path
from uuid import uuid4

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from clinic_platform.delegation.routes import DelegationAccessFilter
from tests.secure_account_lifecycle.conftest import migrate


HEAD = "016_delegate_patient_access"


def _expected_predecessor() -> str:
    versions_dir = Path(__file__).resolve().parents[2] / "migrations" / "versions"
    return (
        "015_extend_local_discovery"
        if (versions_dir / "015_extend_local_discovery.py").exists()
        else "014_reconcile_clinic_payments"
    )


def test_default_off_omits_delegation_and_favorites_routes(monkeypatch):
    from main import create_app

    monkeypatch.setenv("ACCOUNT_LIFECYCLE_ENABLED", "true")
    monkeypatch.setenv("CLINIC_DIRECTORY_ENABLED", "true")
    monkeypatch.setenv("DOCTOR_INVENTORY_ENABLED", "true")
    monkeypatch.setenv("BOOKING_AUTHORITY_ENABLED", "true")
    monkeypatch.setenv("PATIENT_PORTAL_ENABLED", "true")
    monkeypatch.setenv("PRIVACY_RIGHTS_ENABLED", "true")
    monkeypatch.delenv("DELEGATED_ACCESS_ENABLED", raising=False)
    monkeypatch.delenv("PATIENT_FAVORITES_ENABLED", raising=False)

    app = create_app()
    paths = {route.path for route in app.routes}
    assert "/api/v1/me/favorites" not in paths
    assert "/api/v1/me/favorites/{doctor_id}" not in paths
    assert "/api/v1/me/delegations" not in paths
    assert "/api/v1/me/delegations/{delegation_id}" not in paths
    assert "/api/v1/admin/delegations/{delegation_id}/decision" not in paths
    assert "/api/v1/clinics/{clinic_id}/branches/{branch_id}/delegated-appointments" not in paths

    with TestClient(app) as client:
        assert client.get("/api/v1/me/favorites").status_code == 404
        assert client.get("/api/v1/me/delegations").status_code == 404


def test_favorites_can_ship_independently_of_delegated_access(monkeypatch):
    from main import create_app

    monkeypatch.setenv("ACCOUNT_LIFECYCLE_ENABLED", "true")
    monkeypatch.setenv("CLINIC_DIRECTORY_ENABLED", "true")
    monkeypatch.setenv("DOCTOR_INVENTORY_ENABLED", "true")
    monkeypatch.setenv("BOOKING_AUTHORITY_ENABLED", "true")
    monkeypatch.setenv("PATIENT_PORTAL_ENABLED", "true")
    monkeypatch.setenv("PATIENT_FAVORITES_ENABLED", "true")
    monkeypatch.delenv("DELEGATED_ACCESS_ENABLED", raising=False)

    paths = {route.path for route in create_app().routes}
    assert "/api/v1/me/favorites" in paths
    assert "/api/v1/me/favorites/{doctor_id}" in paths
    assert "/api/v1/me/delegations" not in paths
    assert "/api/v1/admin/delegations/{delegation_id}/decision" not in paths


def test_delegation_access_log_redacts_sensitive_paths_and_queries():
    cases = (
        ("/api/v1/me/favorites?x=secret", "/api/v1/me/favorites"),
        ("/api/v1/me/favorites/11111111-1111-1111-1111-111111111111?tok=abc", "/api/v1/me/favorites/{doctor_id}"),
        ("/api/v1/me/delegations?foo=bar", "/api/v1/me/delegations"),
        ("/api/v1/me/delegations/22222222-2222-2222-2222-222222222222", "/api/v1/me/delegations/{id}"),
        (
            "/api/v1/me/delegations/22222222-2222-2222-2222-222222222222/appointments?limit=20",
            "/api/v1/me/delegations/{id}/appointments",
        ),
        (
            "/api/v1/me/delegations/22222222-2222-2222-2222-222222222222/appointments/33333333-3333-3333-3333-333333333333",
            "/api/v1/me/delegations/{id}/appointments/{appointment_id}",
        ),
        (
            "/api/v1/me/delegations/22222222-2222-2222-2222-222222222222/appointments/33333333-3333-3333-3333-333333333333/cancel",
            "/api/v1/me/delegations/{id}/appointments/{appointment_id}/cancel",
        ),
        (
            "/api/v1/admin/delegations/44444444-4444-4444-4444-444444444444/decision",
            "/api/v1/admin/delegations/{id}/decision",
        ),
        (
            "/api/v1/clinics/55555555-5555-5555-5555-555555555555/branches/66666666-6666-6666-6666-666666666666/delegated-appointments",
            "/api/v1/clinics/{clinic_id}/branches/{branch_id}/delegated-appointments",
        ),
    )
    for raw, expected in cases:
        record = logging.LogRecord(
            "uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
            ("127.0.0.1", "GET", raw, "1.1", 200), None,
        )
        assert DelegationAccessFilter().filter(record)
        assert record.args[2] == expected
        for forbidden in ("11111111", "22222222", "33333333", "44444444", "55555555", "66666666", "secret", "tok=abc"):
            assert forbidden not in record.getMessage()


def test_016_migration_linear_head_forced_rls_and_guarded_downgrade(identity_postgres):
    target = identity_postgres
    root = Path(__file__).resolve().parents[2]
    cfg = Config()
    cfg.set_main_option("script_location", str(root / "migrations"))
    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == [HEAD]
    predecessor = _expected_predecessor()
    assert script.get_revision(HEAD).down_revision == predecessor

    migrate(target, "upgrade", HEAD)
    tables = import_module(f"migrations.versions.{HEAD}").TABLES
    assert set(tables) == {"favorites", "patient_delegations", "delegation_audit"}

    # Forced RLS + zero direct runtime SELECT on all new tables
    with target.writer.connect() as db:
        for table in tables:
            assert db.execute(
                text("SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE oid = to_regclass(:name)"),
                {"name": table},
            ).one() == (True, True)
    for table in tables:
        with pytest.raises(DBAPIError), target.runtime.begin() as db:
            db.execute(text(f"SELECT * FROM {table}"))

    # Clean empty round-trip: upgrade -> downgrade -> upgrade
    migrate(target, "downgrade", predecessor)
    with target.writer.connect() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == predecessor
        for table in tables:
            assert db.scalar(text(f"SELECT to_regclass('{table}')")) is None

    migrate(target, "upgrade", HEAD)

    # Immutable delegation_audit protects against UPDATE / DELETE / TRUNCATE
    with target.runtime.begin() as db:
        db.execute(text("SELECT delegation_record_denial('delegation_list', 'delegation', 'unauthorized', 'req-imm-018')"))
    with pytest.raises(DBAPIError), target.writer.begin() as db:
        db.execute(text("DELETE FROM delegation_audit"))
    with pytest.raises(DBAPIError), target.writer.begin() as db:
        db.execute(text("UPDATE delegation_audit SET reason_code = 'tampered'"))

    # Guarded downgrade refuses execution when evidence rows exist
    with pytest.raises(RuntimeError, match="Preserve Feature 018"):
        migrate(target, "downgrade", predecessor)
