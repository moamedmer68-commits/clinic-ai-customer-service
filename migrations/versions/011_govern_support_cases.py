"""Add Feature 013 (OPS-02) support case governance, temporary grants, notifications and routing."""

from importlib import import_module
from pathlib import Path

from sqlalchemy import text


revision = "011_govern_support_cases"
down_revision = "010_run_clinic_shift"
branch_labels = None
depends_on = None

TABLES = (
    "support_grants",
    "notifications",
    "support_routing_configs",
)

OPERATIONS = (
    "support_gov_record_denial(text, text, text, text)",
    "support_gov_upsert_routing_config(uuid, uuid, jsonb, text)",
    "support_gov_get_fallback_contact(uuid, uuid, text)",
    "support_gov_create_case(jsonb, text)",
    "support_gov_list_cases(uuid, uuid, text, boolean, integer, text)",
    "support_gov_get_case(uuid, text)",
    "support_gov_update_case(uuid, jsonb, text)",
    "support_gov_add_reply(uuid, jsonb, text)",
    "support_gov_escalate_overdue(jsonb, text)",
    "support_gov_create_grant(uuid, jsonb, text)",
    "support_gov_revoke_grant(uuid, jsonb, text)",
    "support_gov_process_notification_retry(uuid, jsonb, text)",
    "support_gov_list_branch_alerts(uuid, uuid, integer, text)",
    "support_gov_ack_branch_alert(uuid, uuid, uuid, jsonb, text)",
    "support_gov_list_clinic_audit(uuid, uuid, uuid, integer, text)",
    "support_gov_admin_overview(text)",
    "support_gov_admin_health(boolean, text)",
    "support_gov_list_flags(text)",
    "support_gov_upsert_flag(jsonb, text)",
    "support_gov_admin_audit(uuid, uuid, integer, text)",
    "support_gov_admin_users(text, text, integer, text)",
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
            f'CREATE POLICY support_gov_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)'
        )
    for operation in OPERATIONS:
        db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {operation} TO {runtime}")


def downgrade():
    db, schema, _, _ = _target()
    for table in TABLES:
        if db.scalar(text(f"SELECT EXISTS (SELECT FROM {table})")):
            raise RuntimeError(
                "Disable support governance and preserve committed support governance evidence before downgrade"
            )
    if db.scalar(text("SELECT EXISTS (SELECT FROM ticket_replies WHERE audience = 'internal')")):
        raise RuntimeError("Preserve committed internal ticket notes before downgrade")
    if db.scalar(text(
        "SELECT EXISTS (SELECT FROM outbox_events WHERE kind IN ("
        "'support_case.created', 'support_case.escalated', 'support_case.closed', 'support_grant.revoked'))"
    )):
        raise RuntimeError("Preserve committed support governance outbox events before downgrade")
    if db.scalar(text(
        "SELECT EXISTS (SELECT FROM idempotency_keys WHERE operation IN ("
        "'support_case_create', 'support_case_update', 'support_case_reply', 'support_case_escalate', "
        "'support_grant_create', 'support_grant_revoke', 'support_alert_ack', 'support_flag_update'))"
    )):
        raise RuntimeError("Preserve committed support governance idempotency receipts before downgrade")
    if db.scalar(text(
        "SELECT EXISTS (SELECT FROM audit_logs WHERE action IN ("
        "'support_case_create', 'support_case_read', 'support_case_update', 'support_case_reply', "
        "'support_case_escalate', 'support_grant_create', 'support_grant_read', 'support_grant_revoke', "
        "'support_activity_read', 'support_inbox_read', 'support_inbox_ack', 'support_overview_read', "
        "'support_flag_update', 'support_health_read') "
        "OR resource_type IN ('support_grant', 'notification', 'feature_flag', 'operational_alert'))"
    )):
        raise RuntimeError("Preserve committed support governance audit logs before downgrade")
    script = Path(__file__).with_name("011_govern_support_cases_downgrade.sql").read_text(encoding="utf-8-sig")
    db.execution_options(no_parameters=True).exec_driver_sql(script.replace("@schema@", schema))
