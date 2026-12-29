"""Add Feature 018 (PAT-03) patient favorites, reviewed delegations and append-only delegation audit."""

from importlib import import_module
from pathlib import Path

from sqlalchemy import text


revision = "016_delegate_patient_access"
down_revision = (
    "015_extend_local_discovery"
    if Path(__file__).with_name("015_extend_local_discovery.py").exists()
    else "014_reconcile_clinic_payments"
)
branch_labels = None
depends_on = None

TABLES = ("favorites", "patient_delegations", "delegation_audit")

COMMANDS = (
    "delegation_record_denial(text, text, text, text)",
    "delegation_list_favorites(text)",
    "delegation_put_favorite(uuid, text)",
    "delegation_delete_favorite(uuid, text)",
    "delegation_list_mine(text)",
    "delegation_request_create(jsonb, text)",
    "delegation_admin_decide(uuid, jsonb, text)",
    "delegation_revoke(uuid, text)",
    "delegation_book_appointment(uuid, uuid, jsonb, text)",
    "delegation_list_appointments(uuid, text)",
    "delegation_get_appointment(uuid, uuid, text)",
    "delegation_cancel_appointment(uuid, uuid, jsonb, text)",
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
        db.exec_driver_sql(f'CREATE POLICY delegation_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)')
    for signature in COMMANDS:
        db.exec_driver_sql(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {signature} TO {runtime}")


def downgrade():
    db, schema, _, _ = _target()
    for table in TABLES:
        if db.scalar(text(f"SELECT EXISTS (SELECT FROM {table})")):
            raise RuntimeError("Preserve Feature 018 delegation, favorites and audit evidence before downgrading")
    if db.scalar(text("SELECT EXISTS (SELECT FROM files WHERE purpose = 'delegation_evidence')")):
        raise RuntimeError("Preserve Feature 018 delegation evidence files before downgrading")
    sql = Path(__file__).with_name("016_delegate_patient_access_downgrade.sql").read_text(encoding="utf-8")
    db.execution_options(no_parameters=True).exec_driver_sql(sql.replace("@schema@", schema))
