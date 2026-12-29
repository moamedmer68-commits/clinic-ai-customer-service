"""Add Feature 017 local discovery insurance, conditional reviews, and audit tables."""

from importlib import import_module
from pathlib import Path

from sqlalchemy import text


revision = "015_extend_local_discovery"
down_revision = "014_reconcile_clinic_payments"
branch_labels = None
depends_on = None

TABLES = (
    "insurance_providers",
    "branch_insurance",
    "reviews",
    "local_discovery_audit",
)

OPERATIONS = (
    "local_discovery_record_denial(text, text, text)",
    "local_discovery_list_insurers(text)",
    "local_discovery_published_snapshot(date, text, text)",
    "local_discovery_doctor_reviews(uuid, text)",
    "local_discovery_upsert_branch_insurance(uuid, uuid, jsonb, integer, text)",
    "local_discovery_update_branch_coordinates(uuid, uuid, numeric, numeric, integer, text)",
)

INTERNAL_HELPERS = (
    "local_discovery_audit_append(uuid, uuid, uuid, text, text, text, text)",
    "local_discovery_resolve_manager(uuid, uuid)",
    "local_discovery_check_branch_insurance_overlap()",
)


def _target():
    return import_module("migrations.versions.004_verify_clinic_directory")._target()


def upgrade():
    db, schema, runtime, owner = _target()
    script = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")
    db.execution_options(no_parameters=True).exec_driver_sql(script.replace("@schema@", schema))
    for table in TABLES:
        db.exec_driver_sql(f"REVOKE ALL ON TABLE {table} FROM PUBLIC, {runtime}")
        db.exec_driver_sql(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        db.exec_driver_sql(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        db.exec_driver_sql(
            f'CREATE POLICY local_discovery_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)'
        )
    for signature in INTERNAL_HELPERS:
        db.exec_driver_sql(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC, {runtime}")
    for signature in OPERATIONS:
        db.exec_driver_sql(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {signature} TO {runtime}")


def downgrade():
    db, schema, _runtime, _owner = _target()
    for table in TABLES:
        if db.scalar(text(f"SELECT EXISTS (SELECT FROM {table})")):
            raise RuntimeError(
                "Preserve Feature 017 local discovery insurance, review, and audit records before downgrading"
            )
    script = Path(__file__).with_name("015_extend_local_discovery_downgrade.sql").read_text(encoding="utf-8")
    db.execution_options(no_parameters=True).exec_driver_sql(script.replace("@schema@", schema))
