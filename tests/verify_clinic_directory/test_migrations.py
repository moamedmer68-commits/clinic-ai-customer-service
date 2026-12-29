"""Migration, single-head, forced-RLS and downgrade-guard tests for Feature 006 (T004)."""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from tests.secure_account_lifecycle.conftest import migrate

HEAD = "004_verify_clinic_directory"
PREDECESSOR = "003_workplace_grants"
FORCED_NEW_TABLES = {
    "areas",
    "files",
    "doctors",
    "doctor_branches",
    "verifications",
    "doctor_qualifications",
    "specializations",
    "doctor_specializations",
    "consultation_types",
    "services",
    "pricing",
    "feature_flags",
    "directory_continuity_obligations",
    "directory_schedule_import_quarantine",
    "directory_command_receipts",
}


def test_directory_migration_upgrade_downgrade_reupgrade_and_forced_rls(identity_postgres):
    target = identity_postgres
    root = Path(__file__).resolve().parents[2]
    config = Config()
    config.set_main_option("script_location", str(root / "migrations"))
    script = ScriptDirectory.from_config(config)
    assert len(script.get_heads()) == 1
    assert HEAD in {revision.revision for revision in script.iterate_revisions("heads", "base")}
    assert script.get_revision(HEAD).down_revision == PREDECESSOR

    rehearsal_cfg = Config()
    rehearsal_cfg.set_main_option("script_location", str(root / "deployment/rehearsal/alembic"))
    assert ScriptDirectory.from_config(rehearsal_cfg).get_heads() == ["004_privacy_restore"]

    migrate(target, "upgrade", PREDECESSOR)
    with target.writer.begin() as db:
        db.execute(text("CREATE TABLE legacy_directory_probe (value text NOT NULL)"))
        db.execute(text("INSERT INTO legacy_directory_probe VALUES ('preserved')"))

    migrate(target, "upgrade", HEAD)
    with target.writer.connect() as db:
        rls_tables = set(db.scalars(text("""
            SELECT relname FROM pg_class
            WHERE relnamespace = current_schema()::regnamespace
              AND relrowsecurity AND relforcerowsecurity
        """)))
        assert FORCED_NEW_TABLES <= rls_tables

    for table in ("files", "doctors", "verifications", "services", "pricing", "feature_flags"):
        with pytest.raises(DBAPIError), target.runtime.begin() as db:
            db.execute(text(f"SELECT * FROM {table}"))

    migrate(target, "downgrade", PREDECESSOR)
    with target.writer.connect() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == PREDECESSOR
        assert db.scalar(text("SELECT to_regclass('verifications')")) is None
        assert db.scalar(text("SELECT value FROM legacy_directory_probe")) == "preserved"

    migrate(target, "upgrade", HEAD)
    with target.writer.connect() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == HEAD
        assert db.scalar(text("SELECT value FROM legacy_directory_probe")) == "preserved"


def test_downgrade_refuses_when_committed_directory_evidence_exists(directory_env):
    env = directory_env
    env.upload_accepted_file("founder", "clinic_license")
    with pytest.raises(RuntimeError, match="preserve committed evidence"):
        migrate(env.db, "downgrade", PREDECESSOR)
