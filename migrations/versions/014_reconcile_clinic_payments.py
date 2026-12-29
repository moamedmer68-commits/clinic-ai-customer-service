"""Add the default-off sandbox electronic payment ledger."""

from importlib import import_module
from pathlib import Path

from sqlalchemy import text


revision = "014_reconcile_clinic_payments"
down_revision = (
    "013_deliver_queue_updates"
    if Path(__file__).with_name("013_deliver_queue_updates.py").exists()
    else "012_ground_clinic_reception"
)
branch_labels = None
depends_on = None

TABLES = ("checkout_sessions", "billing_inbox_events", "billing_refunds", "billing_audit")
COMMANDS = (
    "billing_record_denial(text, text, text)",
    "billing_payment_quote(uuid, text)",
    "billing_checkout(uuid, uuid, jsonb, text)",
    "billing_my_payments(uuid, integer, timestamptz, uuid, text)",
    "billing_post_event(jsonb, text)",
    "billing_confirm(uuid, text)",
    "billing_request_refund(uuid, uuid, jsonb, text)",
    "billing_approve_refund(uuid, uuid, uuid, integer, text)",
    "billing_settle_refund(uuid, uuid, uuid, text, text)",
    "billing_settlement(uuid, uuid, date, text)",
    "billing_admin_exceptions(text)",
)


def _target():
    return import_module("migrations.versions.004_verify_clinic_directory")._target()


def upgrade():
    db, schema, runtime, owner = _target()
    sql = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")
    db.execution_options(no_parameters=True).exec_driver_sql(sql.replace("@schema@", schema))
    for table in TABLES:
        db.exec_driver_sql(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        db.exec_driver_sql(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        db.exec_driver_sql(f'CREATE POLICY billing_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)')
    for signature in COMMANDS:
        db.exec_driver_sql(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {signature} TO {runtime}")


def downgrade():
    db, _, _, _ = _target()
    for table in TABLES:
        if db.scalar(text(f"SELECT EXISTS (SELECT FROM {table})")):
            raise RuntimeError("Preserve sandbox payment and audit evidence before downgrading")
    for signature in reversed(COMMANDS):
        db.exec_driver_sql(f"DROP FUNCTION {signature}")
    db.exec_driver_sql("DROP TRIGGER billing_require_original_refund_method ON payments")
    db.exec_driver_sql("DROP FUNCTION billing_require_original_refund_method()")
    db.exec_driver_sql("ALTER TABLE payments DROP CONSTRAINT fk_payments_sandbox_checkout")
    db.exec_driver_sql("DROP FUNCTION billing_refund_projection(billing_refunds)")
    db.exec_driver_sql("DROP FUNCTION billing_projection(checkout_sessions)")
    db.exec_driver_sql("DROP FUNCTION billing_audit_append(uuid,uuid,uuid,text,text,uuid,text,text)")
    db.exec_driver_sql("DROP TABLE billing_refunds, billing_inbox_events, billing_audit, checkout_sessions")
