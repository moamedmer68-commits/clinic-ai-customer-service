"""Add one independently approved, disconnected-by-default sandbox channel."""

from importlib import import_module
from pathlib import Path

from sqlalchemy import text


revision = "020_connect_approved_channel"
down_revision = "018_administer_platform"
branch_labels = None
depends_on = None

TABLES = ("approved_channel_links", "approved_channel_receipts", "approved_channel_audit")
COMMANDS = (
    "approved_channel_workplaces()",
    "approved_channel_command(text, uuid, jsonb, text)",
    "approved_channel_receive(jsonb, text)",
    "approved_channel_deny(text, text)",
)


def _target():
    return import_module("migrations.versions.004_verify_clinic_directory")._target()


def _load(db, schema, suffix):
    sql = Path(__file__).with_name(f"{revision}{suffix}.sql").read_text(encoding="utf-8")
    db.execution_options(no_parameters=True).exec_driver_sql(sql.replace("@schema@", schema))


def upgrade():
    db, schema, runtime, owner = _target()
    _load(db, schema, "")
    for table in TABLES:
        db.exec_driver_sql(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        db.exec_driver_sql(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        db.exec_driver_sql(f"REVOKE ALL ON TABLE {table} FROM PUBLIC, {runtime}")
        db.exec_driver_sql(f'CREATE POLICY approved_channel_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)')
    for signature in COMMANDS:
        db.exec_driver_sql(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {signature} TO {runtime}")


def downgrade():
    db, schema, _, _ = _target()
    for table in TABLES:
        if db.scalar(text(f"SELECT EXISTS (SELECT FROM {table})")):
            raise RuntimeError("Preserve Feature 022 consent, receipts and audit evidence before downgrading")
    _load(db, schema, "_downgrade")
