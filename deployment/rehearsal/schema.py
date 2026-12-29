"""SQLAlchemy tables used by the first rehearsal schema revision."""

from sqlalchemy import (
    BigInteger, Boolean, Column, Connection, DateTime, ForeignKeyConstraint,
    Integer, JSON, MetaData, String, Table, Uuid, text,
)


metadata = MetaData()


def scoped() -> tuple[Column, Column]:
    return Column("clinic_id", Uuid, nullable=False), Column("branch_id", Uuid, nullable=False)


def workspace_reference() -> ForeignKeyConstraint:
    return ForeignKeyConstraint(("clinic_id", "branch_id"), ("workplace.clinic_id", "workplace.branch_id"))


workplace = Table(
    "workplace", metadata, Column("clinic_id", Uuid, primary_key=True),
    Column("branch_id", Uuid, primary_key=True),
)

scope_grant = Table(
    "scope_grant", metadata, *scoped(), Column("role_name", String), Column("actor_id", Uuid),
    Column("purpose", String), Column("revision", String), Column("active", Boolean), workspace_reference(),
)

batch = Table(
    "rehearsal_batch", metadata, Column("id", Uuid, primary_key=True), Column("digest", String),
    Column("mapping_revision", String), Column("stage", Integer), Column("verified", Boolean),
    Column("reconciliation_digest", String),
)

disposition = Table(
    "row_disposition", metadata, *scoped(), Column("id", Uuid, primary_key=True), Column("batch_id", Uuid),
    Column("installation", String), Column("domain", String), Column("source_relation", String),
    Column("source_key_digest", String), Column("row_digest", String), Column("disposition", String),
    Column("reason_code", String), Column("exception_owner", String), Column("blocks_handover", Boolean),
    workspace_reference(),
)

crosswalk = Table(
    "row_target", metadata, *scoped(), Column("batch_id", Uuid),
    Column("row_id", Uuid), Column("target_relation", String), Column("target_id", Uuid), workspace_reference(),
)

account = Table(
    "account_projection", metadata, *scoped(), Column("id", Uuid, primary_key=True), Column("batch_id", Uuid),
    Column("status", String), Column("legacy_number", BigInteger), Column("email_digest", String), workspace_reference(),
)

patient = Table(
    "patient_projection", metadata, *scoped(), Column("id", Uuid, primary_key=True), Column("batch_id", Uuid),
    Column("assigned_number", BigInteger), Column("account_id", Uuid), workspace_reference(),
)

doctor = Table(
    "doctor_assignment", metadata, *scoped(), Column("id", Uuid, primary_key=True), Column("batch_id", Uuid),
    Column("doctor_id", Uuid), Column("proof_digest", String), workspace_reference(),
)

slot = Table(
    "slot_projection", metadata, *scoped(), Column("id", Uuid, primary_key=True), Column("batch_id", Uuid),
    Column("doctor_id", Uuid), Column("assignment_id", Uuid), Column("service_id", Uuid),
    Column("starts_at", DateTime(timezone=True)), Column("ends_at", DateTime(timezone=True)),
    Column("busy_from", DateTime(timezone=True)), Column("busy_until", DateTime(timezone=True)),
    Column("zone", String), Column("offset_minutes", Integer), workspace_reference(),
)

visit = Table(
    "visit_projection", metadata, *scoped(), Column("id", Uuid, primary_key=True), Column("batch_id", Uuid),
    Column("slot_id", Uuid), Column("patient_id", Uuid), Column("amount_minor", BigInteger),
    Column("currency", String), workspace_reference(),
)

history = Table(
    "visit_history", metadata, *scoped(), Column("id", Uuid, primary_key=True), Column("batch_id", Uuid),
    Column("visit_id", Uuid), Column("sequence", Integer), Column("to_status", String),
    Column("actor_id", Uuid), Column("request_id", Uuid), Column("reason_code", String), workspace_reference(),
)

audit = Table(
    "audit_logs", metadata, Column("id", Uuid, primary_key=True), Column("actor_id", Uuid),
    Column("clinic_id", Uuid), Column("branch_id", Uuid), Column("request_id", Uuid),
    Column("action", String), Column("resource_type", String), Column("resource_id", Uuid),
    Column("result", String), Column("reason_code", String), Column("created_at", DateTime(timezone=True)),
)

erasure_tombstone = Table(
    "erasure_tombstone", metadata, *scoped(), Column("id", Uuid, primary_key=True),
    Column("batch_id", Uuid), Column("subject_ref", String), Column("patient_id", Uuid),
    Column("derivative_refs", JSON(none_as_null=True)), Column("journal_revision", Integer),
    Column("applied_at", DateTime(timezone=True)), workspace_reference(),
)

withdrawn_authority = Table(
    "withdrawn_authority", metadata, Column("id", Uuid, primary_key=True), Column("batch_id", Uuid),
    Column("clinic_id", Uuid), Column("branch_id", Uuid), Column("actor_id", Uuid),
    Column("grant_ref", String), Column("journal_revision", Integer),
    Column("withdrawn_at", DateTime(timezone=True)),
)

consent = Table(
    "consent_projection", metadata, Column("id", Uuid, primary_key=True), Column("batch_id", Uuid),
    Column("clinic_id", Uuid), Column("branch_id", Uuid), Column("patient_id", Uuid),
    Column("actor_id", Uuid), Column("purpose", String), Column("policy_version", String),
    Column("decision", String), Column("effective_at", DateTime(timezone=True)),
    Column("proof_digest", String),
)

legal_hold = Table(
    "legal_hold_projection", metadata, *scoped(), Column("id", Uuid, primary_key=True),
    Column("batch_id", Uuid), Column("resource_type", String), Column("resource_id", Uuid),
    Column("resource_ref", String), Column("authority_ref", String), Column("authorized_by", Uuid),
    Column("review_at", DateTime(timezone=True)), Column("released_at", DateTime(timezone=True)),
    workspace_reference(),
)

conversation = Table(
    "conversation_projection", metadata, *scoped(), Column("id", Uuid, primary_key=True),
    Column("batch_id", Uuid), Column("user_id", Uuid), Column("patient_id", Uuid),
    Column("source_ref", String), Column("locale", String), Column("title", String),
    Column("status", String), Column("last_active_at", DateTime(timezone=True)),
    Column("closed_at", DateTime(timezone=True)), Column("draft", JSON(none_as_null=True)),
    Column("draft_expires_at", DateTime(timezone=True)), Column("tombstoned", Boolean),
    workspace_reference(),
)

support_ticket = Table(
    "support_ticket_projection", metadata, *scoped(), Column("id", Uuid, primary_key=True),
    Column("batch_id", Uuid), Column("conversation_id", Uuid), Column("opened_by", Uuid),
    Column("assigned_to", Uuid), Column("kind", String), Column("summary", String),
    Column("status", String), Column("due_at", DateTime(timezone=True)),
    Column("closed_at", DateTime(timezone=True)), workspace_reference(),
)

pending_action = Table(
    "pending_action_projection", metadata, *scoped(), Column("id", Uuid, primary_key=True),
    Column("batch_id", Uuid), Column("source_ref", String), Column("conversation_id", Uuid),
    Column("session_id", Uuid), Column("actor_id", Uuid), Column("patient_id", Uuid),
    Column("operation", String), Column("appointment_id", Uuid), Column("slot_id", Uuid),
    Column("payload_digest", String), Column("expected_version", Integer),
    Column("expires_at", DateTime(timezone=True)), Column("status", String),
    Column("outcome_ref", String), Column("pricing_id", Uuid), Column("price_version", Integer),
    Column("policy_version", Integer), Column("quote", JSON(none_as_null=True)), Column("conversation_version", Integer),
    workspace_reference(),
)

restored_derivative = Table(
    "restored_derivative", metadata, *scoped(), Column("id", Uuid, primary_key=True),
    Column("batch_id", Uuid), Column("kind", String), Column("source_ref", String),
    Column("patient_id", Uuid), Column("content_digest", String), Column("suppressed", Boolean),
    workspace_reference(),
)

context_quarantine = Table(
    "context_quarantine", metadata, Column("id", Uuid, primary_key=True), Column("batch_id", Uuid),
    Column("clinic_id", Uuid), Column("branch_id", Uuid), Column("artifact_kind", String),
    Column("source_ref", String), Column("disposition", String), Column("reason_code", String),
    Column("reconciled", Boolean),
)

restore_privacy_gate = Table(
    "restore_privacy_gate", metadata, Column("batch_id", Uuid, primary_key=True),
    Column("snapshot_revision", Integer), Column("applied_journal_revision", Integer),
    Column("tombstones_applied", Boolean), Column("withdrawals_applied", Boolean),
    Column("holds_applied", Boolean), Column("intents_reconciled", Boolean),
    Column("outbound_deliveries", Integer), Column("replayable_intents", Integer),
)


def seed_workspace(connection: Connection, clinic, branch) -> None:
    connection.execute(workplace.insert().values(clinic_id=clinic, branch_id=branch))


def authorize(connection: Connection, role: str, actor, clinic, branch, purpose: str, revision: str) -> None:
    connection.execute(scope_grant.insert().values(
        clinic_id=clinic, branch_id=branch, role_name=role, actor_id=actor,
        purpose=purpose, revision=revision, active=True,
    ))


def verify_scope(connection: Connection, purpose: str) -> None:
    if not connection.scalar(text("SELECT permitted(:purpose)"), {"purpose": purpose}):
        raise PermissionError("scope_unavailable")
