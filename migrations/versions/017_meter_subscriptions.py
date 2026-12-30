"""Persist clinic subscription terms, invoice intents and quota reservations."""

from importlib import import_module
from pathlib import Path

from sqlalchemy import text


revision = "017_meter_subscriptions"
down_revision = "016_delegate_patient_access"
branch_labels = None
depends_on = None

TABLES = (
    "subscriptions", "subscription_quotes", "subscription_invoices", "subscription_events",
    "subscription_usage", "subscription_audit", "subscription_command_receipts",
)

COMMANDS = (
    "subscription_catalog()",
    "subscription_workplaces()",
    "subscription_owner_command(uuid, text, jsonb, text)",
    "subscription_record_denial(text, text, text)",
    "subscription_post_event(jsonb, text)",
    "subscription_due_renewals(integer, text)",
)


def _target():
    return import_module("migrations.versions.004_verify_clinic_directory")._target()


def _load(db, schema, suffix):
    script = Path(__file__).with_name(f"{revision}{suffix}.sql")
    db.execution_options(no_parameters=True).exec_driver_sql(
        script.read_text(encoding="utf-8").replace("@schema@", schema)
    )


def upgrade():
    db, schema, runtime, owner = _target()
    _load(db, schema, "")
    for table in TABLES:
        db.exec_driver_sql(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        db.exec_driver_sql(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        db.exec_driver_sql(f"REVOKE ALL ON TABLE {table} FROM PUBLIC, {runtime}")
        db.exec_driver_sql(
            f'CREATE POLICY subscription_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)'
        )
    for signature in COMMANDS:
        db.exec_driver_sql(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {signature} TO {runtime}")


def downgrade():
    db, schema, _, _ = _target()
    for table in TABLES:
        if db.scalar(text(f"SELECT EXISTS (SELECT FROM {table})")):
            raise RuntimeError("Preserve Feature 019 terms, usage and audit before downgrading")
    _load(db, schema, "_downgrade")
