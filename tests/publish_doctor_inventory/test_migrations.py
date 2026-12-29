from importlib import import_module

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from tests.secure_account_lifecycle.conftest import migrate


def test_default_off_keeps_directory_routes_mounted(monkeypatch):
    from main import create_app

    monkeypatch.setenv("ACCOUNT_LIFECYCLE_ENABLED", "true")
    monkeypatch.setenv("CLINIC_DIRECTORY_ENABLED", "true")
    monkeypatch.delenv("DOCTOR_INVENTORY_ENABLED", raising=False)
    paths = {route.path for route in create_app().routes}
    assert not any(path.endswith("/hours") or path.endswith("/slots") for path in paths)
    assert "/api/v1/clinics/{clinic_id}/preview" in paths


def test_008_migration_forces_rls_and_reverses_only_when_empty(identity_postgres):
    target = identity_postgres
    revision = "005_publish_doctor_inventory"
    predecessor = "004_verify_clinic_directory"
    migrate(target, "upgrade", revision)
    tables = import_module(f"migrations.versions.{revision}").TABLES
    with target.writer.connect() as db:
        forced = set(db.scalars(text("""
            SELECT relname FROM pg_class WHERE relnamespace=current_schema()::regnamespace
               AND relrowsecurity AND relforcerowsecurity
        """)))
        assert set(tables) <= forced
    for table in tables:
        with pytest.raises(DBAPIError), target.runtime.begin() as db:
            db.execute(text(f"SELECT * FROM {table}"))
    migrate(target, "downgrade", predecessor)
    with target.writer.connect() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == predecessor
        assert db.scalar(text("SELECT to_regclass('appointment_slots')")) is None
    migrate(target, "upgrade", revision)
    with target.runtime.begin() as db:
        db.execute(text("SELECT schedule_record_denial('hours_read','not_found','synthetic-test')"))
    with pytest.raises(RuntimeError, match="preserve committed scheduling evidence"):
        migrate(target, "downgrade", predecessor)
