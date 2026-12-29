"""Add the isolated schedule and synthetic continuity schema."""

from importlib import import_module

from sqlalchemy import text


revision = "006_publish_doctor_inventory"
down_revision = "005_discover_providers"
branch_labels = None
depends_on = None

TABLES = (
    "schedule_versions", "working_hours", "schedule_exceptions", "appointment_slots",
    "schedule_fixture_commitments", "schedule_closure_cases", "schedule_previews",
    "schedule_outbox", "schedule_audit",
)

OPERATIONS = (
    "schedule_context(uuid, uuid, uuid, text, jsonb, text)",
    "schedule_commit(uuid, uuid, uuid, text, jsonb, jsonb, text)",
    "schedule_public_slots(uuid, uuid, uuid, date, date)",
    "schedule_live_next_times(uuid[], date, date)",
    "schedule_record_denial(text, text, text)",
)


def _target():
    return import_module("migrations.versions.004_verify_clinic_directory")


def upgrade():
    previous = _target()
    db, schema, runtime, owner = previous._target()
    from pathlib import Path

    script = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8-sig")
    db.execution_options(no_parameters=True).exec_driver_sql(script.replace("@schema@", schema))
    for table in TABLES:
        db.exec_driver_sql(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        db.exec_driver_sql(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        db.exec_driver_sql(
            f'CREATE POLICY scheduling_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)'
        )
    for operation in OPERATIONS:
        db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {operation} TO {runtime}")


def downgrade():
    db, _, _, _ = _target()._target()
    for table in TABLES:
        if db.scalar(text(f"SELECT EXISTS (SELECT FROM {table})")):
            raise RuntimeError("Disable doctor inventory and preserve committed scheduling evidence before downgrade")
    if db.scalar(text("SELECT EXISTS (SELECT FROM directory_command_receipts WHERE starts_with(operation, 'schedule_'))")):
        raise RuntimeError("Disable doctor inventory and preserve command receipts before downgrade")
    db.exec_driver_sql("DROP FUNCTION " + ", ".join(OPERATIONS))
    db.exec_driver_sql("""DROP FUNCTION schedule_cases(uuid), schedule_impact(uuid, uuid, uuid, tstzrange),
        schedule_actor(uuid, uuid, uuid, boolean, boolean), schedule_audit_allow(uuid, uuid, uuid, text, text),
        schedule_rules_conflict(uuid, jsonb)""")
    db.exec_driver_sql("DROP TABLE " + ", ".join(reversed(TABLES)))
    db.exec_driver_sql("""ALTER TABLE doctor_branches DROP CONSTRAINT schedule_assignment_doctor_key,
        DROP CONSTRAINT schedule_assignment_scope_key;
        ALTER TABLE services DROP CONSTRAINT schedule_service_scope_key""")
