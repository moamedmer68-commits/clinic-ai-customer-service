from importlib import import_module
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from tests.secure_account_lifecycle.conftest import identity_postgres, migrate


REVISION = "017_meter_subscriptions"
PARENT = "016_delegate_patient_access"


def test_linear_migration_and_runtime_privileges(identity_postgres):
    cfg = Config()
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parents[2] / "migrations"))
    script = ScriptDirectory.from_config(cfg)
    assert len(script.get_heads()) == 1
    assert script.get_revision(REVISION).down_revision == PARENT

    migrate(identity_postgres, "upgrade", REVISION)
    tables = import_module(f"migrations.versions.{REVISION}").TABLES
    with identity_postgres.runtime.begin() as db:
        for table in tables:
            assert db.execute(
                text("SELECT relrowsecurity, relforcerowsecurity, has_table_privilege(oid, 'SELECT') "
                     "FROM pg_class WHERE oid = to_regclass(:name)"), {"name": table},
            ).one() == (True, True, False)

    migrate(identity_postgres, "downgrade", PARENT)
    migrate(identity_postgres, "upgrade", REVISION)
    with identity_postgres.runtime.begin() as db:
        db.execute(text("SELECT subscription_record_denial('status', 'unauthorized', 'test-019')"))
    with pytest.raises(DBAPIError), identity_postgres.writer.begin() as db:
        db.execute(text("DELETE FROM subscription_audit"))
    with pytest.raises(RuntimeError, match="Preserve Feature 019"):
        migrate(identity_postgres, "downgrade", PARENT)
