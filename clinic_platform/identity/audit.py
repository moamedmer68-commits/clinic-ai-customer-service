"""Minimal append-only audit evidence for Feature 003 identity operations (fail-closed)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from clinic_platform.audit.writer import audit_logs


class AuditUnavailableError(Exception):
    """Raised whenever required audit evidence cannot be persisted (must fail closed 503)."""


def record_identity_allow(
    db: Connection,
    *,
    request_id: str,
    actor_id: UUID | None,
    action: str,
    resource_type: str,
    resource_id: UUID | None = None,
) -> None:
    try:
        db.execute(audit_logs.insert().values(
            actor_id=actor_id,
            clinic_id=None,
            branch_id=None,
            request_id=request_id[:64],
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            result="allow",
            reason_code="authorized",
        ))
    except SQLAlchemyError as exc:
        raise AuditUnavailableError("required_audit_failed") from exc


def record_identity_deny(
    engine: Engine,
    *,
    request_id: str,
    action: str,
    resource_type: str,
    reason: str,
    actor_id: UUID | None = None,
    resource_id: UUID | None = None,
) -> None:
    """Commit denial evidence in an independent transaction; raise AuditUnavailableError on failure."""
    try:
        with engine.begin() as db:
            db.execute(audit_logs.insert().values(
                actor_id=actor_id,
                clinic_id=None,
                branch_id=None,
                request_id=request_id[:64],
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                result="deny",
                reason_code=reason,
            ))
    except SQLAlchemyError as exc:
        raise AuditUnavailableError("required_audit_failed") from exc
