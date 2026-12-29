"""Add Feature 014 (AI-01 + AI-02) grounded clinic reception tables, RLS and functions."""

from importlib import import_module
from pathlib import Path

from sqlalchemy import text


revision = "012_ground_clinic_reception"
down_revision = (
    "011_govern_support_cases"
    if Path(__file__).with_name("011_govern_support_cases.py").exists()
    else "010_run_clinic_shift"
)
branch_labels = None
depends_on = None

TABLES = (
    "receptionist_configs",
    "knowledge_bases",
    "knowledge_documents",
    "knowledge_chunks",
    "conversations",
    "messages",
    "pending_actions",
    "ai_usage",
)

OPERATIONS = (
    "assistant_record_denial(text, text, text, text)",
    "assistant_get_config(uuid, uuid, text)",
    "assistant_upsert_config(uuid, jsonb, text)",
    "assistant_list_knowledge(uuid, uuid, text, text, text)",
    "assistant_draft_knowledge(uuid, jsonb, text)",
    "assistant_publish_knowledge(uuid, uuid, jsonb, jsonb, text)",
    "assistant_withdraw_knowledge(uuid, uuid, jsonb, text)",
    "assistant_search_chunks(uuid, uuid, text, text, text, integer)",
    "assistant_list_conversations(uuid, integer, text)",
    "assistant_create_conversation(uuid, jsonb, text)",
    "assistant_get_conversation(uuid, uuid, text)",
    "assistant_delete_conversation(uuid, uuid, text)",
    "assistant_clinic_context(uuid, uuid, uuid, text)",
    "assistant_commit_turn(uuid, uuid, jsonb, text)",
    "assistant_claim_pending_action(uuid, uuid, uuid, jsonb, text)",
    "assistant_finish_pending_action(uuid, uuid, uuid, jsonb, text)",
    "assistant_create_handoff(uuid, uuid, jsonb, text)",
    "assistant_list_handoffs(uuid, uuid, text, text)",
    "assistant_ack_handoff(uuid, uuid, jsonb, text)",
    "assistant_record_usage(uuid, jsonb)",
    "assistant_check_budget(uuid)",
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
            f'CREATE POLICY assistant_owner ON {table} TO "{owner}" USING (true) WITH CHECK (true)'
        )
    for operation in OPERATIONS:
        db.exec_driver_sql(f"GRANT EXECUTE ON FUNCTION {operation} TO {runtime}")


def downgrade():
    db, schema, _, _ = _target()
    for table in TABLES:
        if db.scalar(text(f"SELECT EXISTS (SELECT FROM {table})")):
            raise RuntimeError(
                "Disable clinic receptionist assistant and preserve committed assistant evidence before downgrade"
            )
    if db.scalar(text(
        "SELECT EXISTS (SELECT FROM idempotency_keys WHERE operation IN ("
        "'assistant_message', 'assistant_action_decision', 'assistant_handoff', "
        "'assistant_kb_publish', 'assistant_kb_withdraw', 'assistant_config_update'))"
    )):
        raise RuntimeError("Preserve committed assistant idempotency receipts before downgrade")
    if db.scalar(text(
        "SELECT EXISTS (SELECT FROM audit_logs WHERE action IN ("
        "'assistant_config_read', 'assistant_config_update', 'assistant_kb_draft', "
        "'assistant_kb_publish', 'assistant_kb_withdraw', 'assistant_conversation_create', "
        "'assistant_message_send', 'assistant_action_stage', 'assistant_action_decide', "
        "'assistant_handoff', 'assistant_conversation_delete') "
        "OR resource_type IN ("
        "'receptionist_config', 'knowledge_base', 'knowledge_document', "
        "'conversation', 'pending_action'))"
    )):
        raise RuntimeError("Preserve committed assistant audit logs before downgrade")
    script = Path(__file__).with_name("012_ground_clinic_reception_downgrade.sql").read_text(encoding="utf-8-sig")
    db.execution_options(no_parameters=True).exec_driver_sql(script.replace("@schema@", schema))
