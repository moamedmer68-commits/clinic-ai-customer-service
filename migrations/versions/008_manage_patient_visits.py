"""Add Feature 010 (PAT-01) patient self-service visits listing and support ticket fixture schema."""

from importlib import import_module
from pathlib import Path

from sqlalchemy import text


revision = "008_manage_patient_visits"
down_revision = "007_reserve_and_move_visits"
branch_labels = None
depends_on = None

TABLES = (
    "support_tickets",
    "ticket_replies",
)

OPERATIONS = (
    "patient_portal_list_appointments(text, uuid, text, date, date, timestamptz, uuid, integer, text)",
    "patient_portal_create_ticket(jsonb, text)",
    "patient_portal_list_tickets(text, integer, text)",
    "patient_portal_get_ticket(uuid, text)",
    "patient_portal_reply_ticket(uuid, jsonb, text)",
    "patient_portal_close_ticket(uuid, jsonb, text)",
    "patient_portal_record_denial(text, text, text, text)",
)


def _target():
    return import_module("migrations.versions.004_verify_clinic_directory")._target()


def upgrade():
    db, schema, runtime, owner = _target()
    script = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8-sig")
    db.execution_options(no_parameters=True).exec_driver_sql(script.replace("@schema@", schema))
    for table in TABLES:
        db.exec_driver_sql(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        db.exec_driver_sql(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        db.exec_driver_sql(
            f'CREATE POLICY patient_portal_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)'
        )
    for operation in OPERATIONS:
        db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {operation} TO {runtime}")


def downgrade():
    db, schema, _, _ = _target()
    for table in TABLES:
        if db.scalar(text(f"SELECT EXISTS (SELECT FROM {table})")):
            raise RuntimeError("Disable patient portal and preserve committed support ticket evidence before downgrade")
    if db.scalar(text(
        "SELECT EXISTS (SELECT FROM idempotency_keys WHERE operation IN ("
        "'support_ticket_create', 'support_ticket_reply', 'support_ticket_close'))"
    )):
        raise RuntimeError("Preserve committed support ticket idempotency receipts before downgrade")
    if db.scalar(text(
        "SELECT EXISTS (SELECT FROM audit_logs WHERE action IN ("
        "'patient_visits_list', 'support_ticket_create', 'support_ticket_read', "
        "'support_ticket_reply', 'support_ticket_close') OR resource_type = 'support_ticket')"
    )):
        raise RuntimeError("Preserve committed patient portal audit logs before downgrade")
    script = Path(__file__).with_name("008_manage_patient_visits_downgrade.sql").read_text(encoding="utf-8-sig")
    db.execution_options(no_parameters=True).exec_driver_sql(script.replace("@schema@", schema))
