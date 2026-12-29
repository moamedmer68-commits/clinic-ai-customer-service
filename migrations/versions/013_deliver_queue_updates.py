"""Add the default-off waitlist, private queue, and simulated delivery extension."""

from importlib import import_module
from pathlib import Path

from sqlalchemy import text


revision = "013_deliver_queue_updates"
down_revision = "012_ground_clinic_reception"
branch_labels = None
depends_on = None

TABLES = (
    "waiting_lists",
    "notification_preferences",
    "queue_update_audit",
    "queue_update_receipts",
    "inbox_events",
    "queue_stream_events",
)

OPERATIONS = (
    "queue_updates_audit_denial(text, text, text)",
    "queue_updates_waiting(uuid, uuid, text)",
    "queue_updates_join(uuid, uuid, uuid, timestamptz, timestamptz, text, text, text)",
    "queue_updates_match(uuid, uuid, uuid, text)",
    "queue_updates_decide(uuid, uuid, uuid, text, integer, text)",
    "queue_updates_turn(text, text)",
    "queue_updates_branch(uuid, uuid, text, text)",
    "queue_updates_preferences(text)",
    "queue_updates_set_preference(text, text, boolean, text, time, time, integer, text)",
    "queue_updates_inbox(text)",
    "queue_updates_read_notice(uuid, integer, text)",
    "queue_updates_delay(uuid, uuid, uuid, integer, text)",
    "queue_updates_reminders(uuid, uuid, text)",
    "queue_updates_delivery(uuid, uuid, uuid, text, text)",
    "queue_updates_outbox_lease(uuid, integer, integer, text)",
    "queue_updates_outbox_complete(uuid, uuid, text)",
    "queue_updates_outbox_fail(uuid, uuid, text)",
    "queue_updates_outbox_replay(uuid, uuid, uuid, text)",
    "queue_updates_inbox_ingest(uuid, uuid, text, text, text, integer, uuid, text, text)",
)

SUPPORT_RETRY = "support_gov_process_notification_retry"
SUPPORT_RETRY_PRIVATE = "queue_updates_support_retry_original"
SUPPORT_RETRY_ARGS = "(uuid, jsonb, text)"


def _target():
    return import_module("migrations.versions.004_verify_clinic_directory")._target()


def upgrade():
    db, schema, runtime, owner = _target()
    script = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")
    db.execution_options(no_parameters=True).exec_driver_sql(script.replace("@schema@", schema))
    for table in TABLES:
        db.exec_driver_sql(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        db.exec_driver_sql(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        db.exec_driver_sql(f'CREATE POLICY queue_updates_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)')
    for signature in OPERATIONS:
        db.exec_driver_sql(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {signature} TO {runtime}")
    db.exec_driver_sql(f"REVOKE ALL ON FUNCTION {SUPPORT_RETRY_PRIVATE}{SUPPORT_RETRY_ARGS} FROM PUBLIC, {runtime}")
    db.exec_driver_sql(f"REVOKE ALL ON FUNCTION {SUPPORT_RETRY}{SUPPORT_RETRY_ARGS} FROM PUBLIC")
    db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {SUPPORT_RETRY}{SUPPORT_RETRY_ARGS} TO {runtime}")


def downgrade():
    db, schema, runtime, _ = _target()
    for table in TABLES:
        if db.scalar(text(f"SELECT EXISTS (SELECT FROM {table})")):
            raise RuntimeError("Preserve Feature 015 records and audit before downgrade")
    if db.scalar(text("SELECT EXISTS (SELECT FROM notifications WHERE queue_purpose IS NOT NULL)")):
        raise RuntimeError("Preserve Feature 015 delivery evidence before downgrade")
    script = Path(__file__).with_name("013_deliver_queue_updates_downgrade.sql").read_text(encoding="utf-8")
    db.execution_options(no_parameters=True).exec_driver_sql(script.replace("@schema@", schema))
    db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {SUPPORT_RETRY}{SUPPORT_RETRY_ARGS} TO {runtime}")
