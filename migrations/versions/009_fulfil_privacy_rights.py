"""Add Feature 011 (PAT-02) privacy rights, legal holds, retention rules, tombstones and erasure ledger."""

from importlib import import_module
from pathlib import Path

from sqlalchemy import text


revision = "009_fulfil_privacy_rights"
down_revision = "008_manage_patient_visits"
branch_labels = None
depends_on = None

TABLES = (
    "privacy_requests",
    "legal_holds",
    "retention_rules",
    "privacy_tombstones",
    "privacy_erasure_ledger",
)

OPERATIONS = (
    "privacy_record_denial(text, text, text, text)",
    "privacy_list_consents(text)",
    "privacy_record_consent(jsonb, text)",
    "privacy_check_send_permitted(uuid, text)",
    "privacy_correct_contact(jsonb, text)",
    "privacy_create_request(jsonb, text)",
    "privacy_list_requests(text)",
    "privacy_get_request(uuid, text)",
    "privacy_download_export(uuid, text)",
    "privacy_reissue_export(uuid, jsonb, text)",
    "privacy_admin_list_requests(text, integer, text)",
    "privacy_admin_apply_decision(uuid, jsonb, text)",
    "privacy_admin_list_holds(boolean, text)",
    "privacy_admin_create_hold(jsonb, text)",
    "privacy_admin_release_hold(uuid, jsonb, text)",
    "privacy_admin_list_retention_rules(text)",
    "privacy_admin_create_retention_rule(jsonb, text)",
    "privacy_admin_replay_tombstones(jsonb, text)",
    "privacy_admin_check_retrieval_access(text, text, uuid)",
    "privacy_admin_list_audit(integer, text)",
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
            f'CREATE POLICY privacy_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)'
        )
    for operation in OPERATIONS:
        db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {operation} TO {runtime}")


def downgrade():
    db, schema, _, _ = _target()
    for table in TABLES:
        if db.scalar(text(f"SELECT EXISTS (SELECT FROM {table})")):
            raise RuntimeError("Disable privacy rights and preserve committed privacy evidence before downgrade")
    if db.scalar(text(
        "SELECT EXISTS (SELECT FROM consents WHERE purpose IN ('reminders', 'clinic_updates', 'feedback'))"
    )):
        raise RuntimeError("Preserve committed optional consent evidence before downgrade")
    if db.scalar(text(
        "SELECT EXISTS (SELECT FROM files WHERE purpose IN ('privacy_export', 'privacy_attachment'))"
    )):
        raise RuntimeError("Preserve committed privacy file evidence before downgrade")
    if db.scalar(text(
        "SELECT EXISTS (SELECT FROM idempotency_keys WHERE operation IN ("
        "'privacy_request_create', 'privacy_consent_record', 'privacy_contact_correct', "
        "'privacy_decision_apply', 'privacy_hold_create', 'privacy_hold_release', "
        "'privacy_retention_create', 'privacy_export_reissue'))"
    )):
        raise RuntimeError("Preserve committed privacy idempotency receipts before downgrade")
    if db.scalar(text(
        "SELECT EXISTS (SELECT FROM audit_logs WHERE action IN ("
        "'privacy_request_create', 'privacy_request_read', 'privacy_export_download', "
        "'privacy_export_reissue', 'privacy_consent_record', 'privacy_contact_correct', "
        "'privacy_decision_apply', 'privacy_hold_create', 'privacy_hold_release', "
        "'privacy_retention_create', 'privacy_erasure_execute', 'privacy_tombstone_replay', "
        "'privacy_audit_read') OR resource_type IN ("
        "'privacy_request', 'legal_hold', 'retention_rule', 'file', 'erasure_tombstone'))"
    )):
        raise RuntimeError("Preserve committed privacy audit logs before downgrade")
    script = Path(__file__).with_name("009_fulfil_privacy_rights_downgrade.sql").read_text(encoding="utf-8-sig")
    db.execution_options(no_parameters=True).exec_driver_sql(script.replace("@schema@", schema))
