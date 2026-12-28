"""Apply a verified synthetic plan using resumable PostgreSQL transactions."""

import hmac
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import Engine, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError

from deployment.rehearsal.database import check_connection, inferred_schema, set_scope
from deployment.rehearsal.evidence import record_decision
from deployment.rehearsal.ledger import row_record
from deployment.rehearsal.manifest import digest_document
from deployment.rehearsal.reconcile import PROJECTION, scoped_report
from deployment.rehearsal.schema import batch, crosswalk, disposition, verify_scope


STAGES = {
    1: ("account_projection", "patient_projection", "doctor_assignment", "slot_projection"),
    2: ("visit_projection", "visit_history"),
}


class BatchError(ValueError):
    pass


class RehearsalInterrupted(RuntimeError):
    """Signals the test-injected interruption after a committed checkpoint."""


def checked_scopes(connection, plan, purpose: str) -> dict:
    manifest = plan.manifest
    if manifest.valid_until <= datetime.now(UTC):
        raise BatchError("invalid_manifest")
    scopes = {}
    for source in manifest.sources:
        key = source.clinic, source.branch
        if scopes.setdefault(key, source.revision) != source.revision:
            raise BatchError("scope_unavailable")
    for (clinic, branch), revision in scopes.items():
        set_scope(connection, manifest.actor, clinic, branch, revision)
        verify_scope(connection, purpose)
    return scopes


def check_plan(engine: Engine, plan) -> dict:
    schema = inferred_schema(engine, "import")
    with engine.begin() as connection:
        check_connection(connection, schema, "import")
        return checked_scopes(connection, plan, "import")


def authorize_result(audit_engine, plan, scopes: dict, action: str, request_id) -> None:
    for (clinic, branch), revision in scopes.items():
        record_decision(audit_engine, actor=plan.manifest.actor, request_id=request_id,
                        action=action, result="allow", reason="verified", clinic=clinic,
                        branch=branch, revision=revision, batch_id=plan.manifest.batch_id)


def insert_records(connection, plan, scope, revision, stage: int) -> None:
    manifest = plan.manifest
    set_scope(connection, manifest.actor, *scope, revision)
    outcomes = [outcome for outcome in plan.outcomes if (outcome.row.source.clinic, outcome.row.source.branch) == scope]
    if stage == 1 and outcomes:
        connection.execute(disposition.insert(), [row_record(outcome, manifest) for outcome in outcomes])
    for name in STAGES[stage]:
        table = PROJECTION[name]
        records = {outcome.records[name]["id"]: outcome.records[name] for outcome in outcomes if name in outcome.records}
        if records:
            connection.execute(table.insert(), list(records.values()))
    links = []
    for outcome in outcomes:
        linked = row_record(outcome, manifest)
        links.extend({"row_id": linked["id"], "batch_id": manifest.batch_id, "clinic_id": scope[0], "branch_id": scope[1],
                      "target_relation": name, "target_id": outcome.records[name]["id"]}
                     for name in STAGES[stage] if name in outcome.records)
    if links:
        connection.execute(crosswalk.insert(), links)


def run_stage(connection, plan, stage: int) -> list[dict] | None:
    manifest = plan.manifest
    scopes = checked_scopes(connection, plan, "import")
    connection.execute(insert(batch).values(id=manifest.batch_id, digest=manifest.digest,
                                           mapping_revision=manifest.mapping_revision, stage=0, verified=False)
                       .on_conflict_do_nothing(index_elements=[batch.c.id]))
    current = connection.execute(select(batch).where(batch.c.id == manifest.batch_id).with_for_update()).mappings().one()
    if current["digest"] != manifest.digest or current["mapping_revision"] != manifest.mapping_revision:
        raise BatchError("review_required")
    if current["stage"] < stage - 1:
        raise BatchError("checkpoint_unavailable")
    reports = None
    if stage == 3:
        reports = []
        for scope, revision in sorted(scopes.items()):
            set_scope(connection, manifest.actor, *scope, revision)
            reports.append(scoped_report(connection, plan, *scope))
        reconciliation_digest = digest_document([report["digest"] for report in reports])
        if current["verified"] and current["reconciliation_digest"] != reconciliation_digest:
            raise BatchError("reconciliation_mismatch")
        if current["stage"] < stage:
            connection.execute(batch.update().where(batch.c.id == manifest.batch_id).values(
                stage=stage, verified=True, reconciliation_digest=reconciliation_digest,
            ))
    elif current["stage"] < stage:
        for scope, revision in scopes.items():
            insert_records(connection, plan, scope, revision, stage)
        connection.execute(batch.update().where(batch.c.id == manifest.batch_id).values(stage=stage))
    return reports


def apply_batch(
    engine: Engine, audit_engine: Engine, plan, review_digest: str, *,
    interrupt_after_slots: bool = False, request_id: UUID | None = None,
) -> dict:
    """Resume the same reviewed batch without returning any unverified outcome."""
    correlation = request_id or uuid4()
    try:
        if not isinstance(review_digest, str) or not hmac.compare_digest(plan.review_digest, review_digest):
            raise BatchError("review_required")
        if plan.blocked:
            raise BatchError("handover_blocked")
        schema = inferred_schema(engine, "import")
        scopes = check_plan(engine, plan)
        authorize_result(audit_engine, plan, scopes, "apply", correlation)
        reports = None
        for stage in (1, 2, 3):
            with engine.begin() as connection:
                check_connection(connection, schema, "import")
                reports = run_stage(connection, plan, stage)
            if stage == 1 and interrupt_after_slots:
                raise RehearsalInterrupted("interrupted_after_slots")
        return {"request_id": str(correlation), "batch_id": str(plan.manifest.batch_id),
                "reconciliation_digest": digest_document([report["digest"] for report in reports]), "scopes": reports}
    except (ValueError, PermissionError, SQLAlchemyError, RuntimeError) as error:
        if isinstance(error, (RehearsalInterrupted, RuntimeError)) and str(error) in {"interrupted_after_slots", "audit_unavailable"}:
            raise
        if isinstance(error, BatchError) and str(error) in {"review_required", "handover_blocked"}:
            reason = "not_ready"
        elif isinstance(error, BatchError) and str(error) == "invalid_manifest":
            reason = "invalid_manifest"
        elif isinstance(error, (PermissionError, ValueError)) and str(error) == "scope_unavailable":
            reason = "scope_unavailable"
        else:
            reason = "conflict"
        record_decision(audit_engine, actor=plan.manifest.actor, request_id=correlation,
                        action="apply", result="deny", reason=reason)
        message = str(error) if isinstance(error, BatchError) else reason
        raise BatchError(message) from error
