from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from tests.secure_account_lifecycle.conftest import migrate


GRANTS_REVISION = "003_workplace_grants"
PREDECESSOR = "002_secure_account_lifecycle"


def test_workplace_migration_upgrade_downgrade_reupgrade(identity_postgres):
    target = identity_postgres
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[2] / "migrations"))
    script = ScriptDirectory.from_config(config)
    assert len(script.get_heads()) == 1
    assert GRANTS_REVISION in {rev.revision for rev in script.walk_revisions()}
    assert script.get_revision(GRANTS_REVISION).down_revision == PREDECESSOR
    migrate(target, "upgrade", PREDECESSOR)
    with target.writer.begin() as db:
        db.execute(text("CREATE TABLE legacy_grant_probe (value text NOT NULL)"))
        db.execute(text("INSERT INTO legacy_grant_probe VALUES ('retained')"))
    migrate(target, "upgrade", GRANTS_REVISION)
    with target.writer.connect() as db:
        tables = set(db.scalars(text("""
            SELECT relname FROM pg_class WHERE relnamespace = current_schema()::regnamespace
               AND relrowsecurity AND relforcerowsecurity
        """)))
        assert {"invitations", "workplace_verified_recipients", "workplace_command_receipts"} <= tables
    for table in ("invitations", "workplace_verified_recipients", "workplace_command_receipts"):
        with pytest.raises(DBAPIError), target.runtime.begin() as db:
            db.execute(text(f"SELECT * FROM {table}"))
    migrate(target, "downgrade", PREDECESSOR)
    with target.writer.connect() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == PREDECESSOR
        assert db.scalar(text("SELECT to_regclass('invitations')")) is None
        assert db.scalar(text("SELECT value FROM legacy_grant_probe")) == "retained"
    migrate(target, "upgrade", GRANTS_REVISION)
    with target.writer.connect() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == GRANTS_REVISION
        assert db.scalar(text("SELECT value FROM legacy_grant_probe")) == "retained"
