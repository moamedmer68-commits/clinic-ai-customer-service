"""Add Feature 012 (OPS-01) clinic shift queue, invoicing, cash collection, expenses and daily close."""

from importlib import import_module
from pathlib import Path

from sqlalchemy import text


revision = "010_run_clinic_shift"
down_revision = (
    "009_fulfil_privacy_rights"
    if Path(__file__).with_name("009_fulfil_privacy_rights.py").exists()
    else "008_manage_patient_visits"
)
branch_labels = None
depends_on = None

TABLES = (
    "queue_entries",
    "invoices",
    "payments",
    "cash_expenses",
    "reconciliations",
)

OPERATIONS = (
    "shift_record_denial(text, text, text, text)",
    "shift_list_appointments(uuid, uuid, date, uuid, uuid, text, text, integer, text)",
    "shift_search_patients(uuid, uuid, text, text, integer, text)",
    "shift_transition_appointment(uuid, uuid, uuid, jsonb, text)",
    "shift_list_queue(uuid, uuid, date, uuid, text, text)",
    "shift_call_queue_entry(uuid, uuid, uuid, jsonb, text)",
    "shift_list_invoices(uuid, uuid, date, uuid, text)",
    "shift_create_invoice(uuid, uuid, jsonb, text)",
    "shift_collect_cash(uuid, uuid, jsonb, text)",
    "shift_get_receipt(uuid, uuid, uuid, text)",
    "shift_refund_cash(uuid, uuid, uuid, jsonb, text)",
    "shift_record_expense(uuid, uuid, jsonb, text)",
    "shift_get_close(uuid, uuid, date, text, text)",
    "shift_submit_close(uuid, uuid, jsonb, text)",
    "shift_approve_close(uuid, uuid, uuid, jsonb, text)",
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
            f'CREATE POLICY shift_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)'
        )
    for operation in OPERATIONS:
        db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {operation} TO {runtime}")


def downgrade():
    db, schema, _, _ = _target()
    for table in TABLES:
        if db.scalar(text(f"SELECT EXISTS (SELECT FROM {table})")):
            raise RuntimeError("Disable clinic shift operations and preserve committed shift evidence before downgrade")
    if db.scalar(text(
        "SELECT EXISTS (SELECT FROM idempotency_keys WHERE operation IN ("
        "'shift_checkin', 'shift_transition', 'shift_queue_call', "
        "'shift_invoice_create', 'shift_cash_collect', 'shift_cash_refund', "
        "'shift_cash_expense', 'shift_close_submit', 'shift_close_approve'))"
    )):
        raise RuntimeError("Preserve committed clinic shift idempotency receipts before downgrade")
    if db.scalar(text(
        "SELECT EXISTS (SELECT FROM audit_logs WHERE action IN ("
        "'shift_agenda_read', 'shift_patient_search', 'shift_checkin', 'shift_transition', "
        "'shift_queue_read', 'shift_queue_call', 'shift_invoice_create', 'shift_cash_collect', "
        "'shift_receipt_read', 'shift_cash_refund', 'shift_cash_expense', 'shift_close_read', "
        "'shift_close_submit', 'shift_close_approve') "
        "OR resource_type IN ('queue_entry', 'invoice', 'payment', 'reconciliation', 'cash_expense'))"
    )):
        raise RuntimeError("Preserve committed clinic shift audit logs before downgrade")
    script = Path(__file__).with_name("010_run_clinic_shift_downgrade.sql").read_text(encoding="utf-8-sig")
    db.execution_options(no_parameters=True).exec_driver_sql(script.replace("@schema@", schema))
