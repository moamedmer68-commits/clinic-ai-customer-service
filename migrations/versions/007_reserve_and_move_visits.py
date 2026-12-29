"""Add Feature 009 (APT-02) single booking authority, history, idempotency and outbox schema."""

from importlib import import_module
from pathlib import Path

from sqlalchemy import text


revision = "007_reserve_and_move_visits"
down_revision = "006_publish_doctor_inventory"
branch_labels = None
depends_on = None

TABLES = (
    "clinic_patients",
    "appointments",
    "appointment_history",
    "idempotency_keys",
    "outbox_events",
)

OPERATIONS = (
    "booking_register_clinic_patient(uuid, uuid, jsonb, text)",
    "booking_create_or_hold(uuid, uuid, text, jsonb, text)",
    "booking_confirm_hold(uuid, uuid, uuid, jsonb, text)",
    "booking_cancel(uuid, uuid, uuid, jsonb, text)",
    "booking_reschedule_retire(uuid, uuid, uuid, jsonb, text)",
    "booking_reschedule_commit_successor(uuid, uuid, uuid, jsonb, jsonb, text)",
    "booking_read(uuid, uuid, uuid, text)",
    "booking_patient_read(uuid, text)",
    "booking_lookup_operation(uuid, uuid, text, text, text)",
    "booking_record_denial(text, text, text)",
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
            f'CREATE POLICY booking_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)'
        )
    for operation in OPERATIONS:
        db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {operation} TO {runtime}")


def downgrade():
    db, schema, _, _ = _target()
    for table in TABLES:
        if db.scalar(text(f"SELECT EXISTS (SELECT FROM {table})")):
            raise RuntimeError("Disable booking authority and preserve committed booking evidence before downgrade")
    script = Path(__file__).with_name("007_reserve_and_move_visits_downgrade.sql").read_text(encoding="utf-8-sig")
    db.execution_options(no_parameters=True).exec_driver_sql(script.replace("@schema@", schema))
