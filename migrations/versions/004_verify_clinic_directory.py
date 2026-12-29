"""Synthetic clinic directory verification, offerings, pricing, X31 and X32."""

from pathlib import Path

import sqlalchemy as sa


revision = "004_verify_clinic_directory"
down_revision = "003_workplace_grants"
branch_labels = None
depends_on = None

TABLES = (
    "areas",
    "files",
    "doctors",
    "doctor_branches",
    "verifications",
    "doctor_qualifications",
    "specializations",
    "doctor_specializations",
    "consultation_types",
    "services",
    "pricing",
    "feature_flags",
    "directory_continuity_obligations",
    "directory_schedule_import_quarantine",
    "directory_command_receipts",
)

COMMANDS = (
    "directory_execute(text, jsonb, text)",
    "directory_public_preview(uuid, text, timestamptz)",
    "directory_record_denial(text, text, text)",
)


def _target():
    from importlib import import_module

    predecessor = import_module("migrations.versions.002_secure_account_lifecycle")
    db, schema, runtime, owner = predecessor.migration_target()
    db.exec_driver_sql(f"SET LOCAL search_path = {schema}, pg_catalog, public, pg_temp")
    return db, schema, runtime, owner


def _load(db, schema, suffix):
    script = Path(__file__).with_name(f"004_verify_clinic_directory{suffix}.sql")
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
            f'CREATE POLICY directory_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)'
        )
    for signature in COMMANDS:
        db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {signature} TO {runtime}")


def downgrade():
    db, schema, _, _ = _target()
    if db.scalar(sa.text("""
        SELECT EXISTS (SELECT FROM verifications)
            OR EXISTS (SELECT FROM doctors)
            OR EXISTS (SELECT FROM files)
            OR EXISTS (SELECT FROM services)
            OR EXISTS (SELECT FROM pricing)
            OR EXISTS (SELECT FROM feature_flags)
            OR EXISTS (SELECT FROM directory_continuity_obligations)
            OR EXISTS (SELECT FROM directory_schedule_import_quarantine)
            OR EXISTS (SELECT FROM directory_command_receipts)
            OR EXISTS (SELECT FROM audit_logs WHERE action LIKE 'directory_%')
    """)):
        raise RuntimeError("Disable clinic directory verification and preserve committed evidence before downgrading")
    _load(db, schema, "_downgrade")
