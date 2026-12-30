"""Add review case moderation and bounded outcome projections."""

from importlib import import_module
from pathlib import Path

from sqlalchemy import text


revision = "019_review_and_measure"
down_revision = "018_administer_platform"
branch_labels = None
depends_on = None

TABLES = ("outcome_review_cases", "outcome_audit")
COMMANDS = (
    "outcome_review_command(text, jsonb, text)",
    "outcome_report(uuid, uuid, text, date, text)",
    "outcome_denial(text, text)",
    "local_discovery_doctor_reviews(uuid, text)",
    "local_discovery_published_snapshot(date, text, text)",
)
LEGACY = (
    ("local_discovery_doctor_reviews", "uuid, text"),
    ("local_discovery_published_snapshot", "date, text, text"),
)


def _target():
    return import_module("migrations.versions.004_verify_clinic_directory")._target()


def _load(db, schema, suffix):
    sql = Path(__file__).with_name(f"{revision}{suffix}.sql").read_text(encoding="utf-8")
    db.execution_options(no_parameters=True).exec_driver_sql(sql.replace("@schema@", schema))


def upgrade():
    db, schema, runtime, owner = _target()
    for name, args in LEGACY:
        db.exec_driver_sql(f"ALTER FUNCTION {name}({args}) RENAME TO {name}_original")
        db.exec_driver_sql(f"REVOKE ALL ON FUNCTION {name}_original({args}) FROM PUBLIC, {runtime}")
    _load(db, schema, "")
    for table in TABLES:
        db.exec_driver_sql(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        db.exec_driver_sql(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        db.exec_driver_sql(f"REVOKE ALL ON TABLE {table} FROM PUBLIC, {runtime}")
        db.exec_driver_sql(
            f'CREATE POLICY outcome_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)'
        )
    for signature in COMMANDS:
        db.exec_driver_sql(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {signature} TO {runtime}")


def downgrade():
    db, schema, runtime, _ = _target()
    for table in TABLES:
        if db.scalar(text(f"SELECT EXISTS (SELECT FROM {table})")):
            raise RuntimeError("Preserve Feature 021 review and reporting evidence before downgrading")
    _load(db, schema, "_downgrade")
    for name, args in LEGACY:
        db.exec_driver_sql(f"ALTER FUNCTION {name}_original({args}) RENAME TO {name}")
        db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {name}({args}) TO {runtime}")
