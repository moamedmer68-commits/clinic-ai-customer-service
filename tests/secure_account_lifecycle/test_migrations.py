"""Fail-first migration, forced-RLS, and pool-reset tests for Feature 003 (T005)."""

from __future__ import annotations

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import DBAPIError

from tests.secure_account_lifecycle.conftest import migrate


FORCED_RLS_TABLES = (
    "clinics",
    "branches",
    "clinic_memberships",
    "user_roles",
    "roles",
    "audit_logs",
    "users",
    "patients",
    "sessions",
    "auth_challenges",
    "auth_factors",
    "identity_login_throttles",
    "consents",
)
IDENTITY_REVISION = "002_secure_account_lifecycle"


def test_single_linear_alembic_head():
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[2] / "migrations"))
    script = ScriptDirectory.from_config(config)
    assert len(script.get_heads()) == 1
    assert IDENTITY_REVISION in {revision.revision for revision in script.walk_revisions()}
    assert script.get_revision(IDENTITY_REVISION).down_revision == "001_workplace_directory"


def test_upgrade_downgrade_reupgrade_and_forced_rls(identity_postgres):
    target = identity_postgres
    with target.migration.begin() as db:
        db.execute(text("CREATE TABLE legacy_account_probe (id integer PRIMARY KEY, label text NOT NULL)"))
        db.execute(text("INSERT INTO legacy_account_probe VALUES (42, 'preserved')"))

    migrate(target, "upgrade", "001_workplace_directory")
    migrate(target, "upgrade", IDENTITY_REVISION)
    with target.migration.connect() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == "002_secure_account_lifecycle"
        rls_tables = set(db.scalars(text(
            "SELECT relname FROM pg_class "
            "WHERE relnamespace = current_schema()::regnamespace AND relrowsecurity AND relforcerowsecurity"
        )).all())
        assert set(FORCED_RLS_TABLES).issubset(rls_tables)
        assert db.scalar(text("SELECT label FROM legacy_account_probe WHERE id = 42")) == "preserved"

    # Exercise this historical revision before and after the predecessor rollback.
    migrate(target, "downgrade", "001_workplace_directory")
    with target.migration.connect() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == "001_workplace_directory"
        assert "auth_challenges" not in inspect(db).get_table_names(schema=target.schema)
        assert db.scalar(text("SELECT label FROM legacy_account_probe WHERE id = 42")) == "preserved"

    migrate(target, "downgrade", "base")
    with target.migration.connect() as db:
        tables = set(inspect(db).get_table_names(schema=target.schema))
        assert tables == {"alembic_version", "legacy_account_probe"}
        assert db.scalar(text("SELECT label FROM legacy_account_probe WHERE id = 42")) == "preserved"

    migrate(target, "upgrade", IDENTITY_REVISION)
    with target.migration.connect() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == "002_secure_account_lifecycle"


def test_runtime_role_cannot_bypass_rls_or_read_unscoped_identity_rows(migrated_identity):
    target = migrated_identity
    with target.writer.begin() as db:
        user_id = db.scalar(text(
            "INSERT INTO users (status, auth_version, display_name, email, phone, locale, audience) "
            "VALUES ('active', 1, 'Synthetic User', 'seeded@example.invalid', '+201000000001', 'ar-EG', 'patient') "
            "RETURNING id"
        ))
        db.execute(text(
            "INSERT INTO patients (user_id, display_name, status) VALUES (:uid, 'Synthetic User', 'active')"
        ), {"uid": user_id})

    with target.runtime.begin() as db:
        assert db.scalars(text("SELECT id FROM users")).all() == []
        assert db.scalars(text("SELECT id FROM patients")).all() == []
        assert db.scalars(text("SELECT id FROM sessions")).all() == []
        assert db.scalars(text("SELECT id FROM auth_factors")).all() == []
        assert db.scalars(text("SELECT id FROM consents")).all() == []

    # Runtime cannot read auth_challenges or login_throttles directly and cannot disable RLS.
    with pytest.raises(DBAPIError), target.runtime.begin() as db:
        db.execute(text("SELECT id FROM auth_challenges"))
    with pytest.raises(DBAPIError), target.runtime.begin() as db:
        db.execute(text("SET LOCAL row_security = off"))
        db.execute(text("SELECT id FROM patients"))
