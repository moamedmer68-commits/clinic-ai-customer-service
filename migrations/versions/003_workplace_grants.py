"""Synthetic workplace grants on the integrated directory and identity schema."""

from pathlib import Path

from alembic import op
import sqlalchemy as sa


revision = "003_workplace_grants"
down_revision = "002_secure_account_lifecycle"
branch_labels = None
depends_on = None

TABLES = ("workplace_verified_recipients", "invitations", "workplace_command_receipts")
COMMANDS = (
    "workplace_execute(text, jsonb, text)",
    "workplace_record_denial(text, text, text)",
)


def _target():
    from importlib import import_module

    predecessor = import_module("migrations.versions.002_secure_account_lifecycle")
    db, schema, runtime, owner = predecessor.migration_target()
    db.exec_driver_sql(f"SET LOCAL search_path = {schema}, pg_catalog, public, pg_temp")
    return db, schema, runtime, owner


def _load(db, schema, suffix):
    script = Path(__file__).with_name(f"003_workplace_grants{suffix}.sql")
    db.execution_options(no_parameters=True).exec_driver_sql(
        script.read_text(encoding="utf-8").replace("@schema@", schema)
    )


def upgrade():
    db, schema, runtime, owner = _target()
    _load(db, schema, "")
    for table in TABLES:
        db.exec_driver_sql(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        db.exec_driver_sql(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        db.exec_driver_sql(
            f'CREATE POLICY workplace_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)'
        )
    for signature in COMMANDS:
        db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {signature} TO {runtime}")
    _load(db, schema, "_directory")


def downgrade():
    db, schema, _, _ = _target()
    if db.scalar(sa.text("""
        SELECT EXISTS (SELECT FROM invitations)
            OR EXISTS (SELECT FROM workplace_command_receipts)
            OR EXISTS (SELECT FROM audit_logs WHERE action LIKE 'workplace_%')
            OR EXISTS (SELECT FROM user_roles WHERE clinic_id IS NULL)
    """)):
        raise RuntimeError("Disable workplace grants and preserve their committed evidence before downgrading")
    _load(db, schema, "_directory_downgrade")
    _load(db, schema, "_downgrade")
