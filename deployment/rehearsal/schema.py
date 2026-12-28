"""SQLAlchemy tables used by the first rehearsal schema revision."""

from sqlalchemy import (
    BigInteger, Boolean, Column, Connection, DateTime, ForeignKeyConstraint,
    Integer, MetaData, String, Table, Uuid, text,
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
