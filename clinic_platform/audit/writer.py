"""Durable minimal evidence for private workplace directory access."""

from collections.abc import Callable
from typing import Protocol
from uuid import UUID

from sqlalchemy import CheckConstraint, Column, ForeignKey, ForeignKeyConstraint, String, Table, Uuid
from sqlalchemy.engine import Connection, Engine

from clinic_platform.identity.models import users
from clinic_platform.schema import metadata, record_columns
from clinic_platform.tenancy.models import branches, clinics


class AuditScope(Protocol):
    actor_id: UUID
    clinic_id: UUID | None
    branch_id: UUID | None


audit_logs = Table(
    "audit_logs", metadata, *record_columns(),
    Column("actor_id", Uuid, ForeignKey(users.c.id), index=True),
    Column("clinic_id", Uuid, ForeignKey(clinics.c.id)),
    Column("branch_id", Uuid),
    Column("request_id", String(64), nullable=False, index=True),
    Column("action", String, nullable=False),
    Column("resource_type", String, nullable=False),
    Column("resource_id", Uuid),
    Column("result", String, nullable=False),
    Column("reason_code", String, nullable=False),
    ForeignKeyConstraint(["clinic_id", "branch_id"], [branches.c.clinic_id, branches.c.id]),
    CheckConstraint("clinic_id IS NOT NULL OR branch_id IS NULL", name="branch_requires_clinic"),
    CheckConstraint("request_id ~ '^[A-Za-z0-9._:-]{1,64}$'", name="request_id"),
    CheckConstraint(
        "action IN ('discovery', 'roster', 'grant', 'withdrawal', 'suspension', 'restoration', "
        "'register', 'login', 'logout', 'profile_read', 'profile_update', 'password_change', "
        "'reset_request', 'reset_confirm', 'session_list', 'session_revoke', "
        "'mfa_enrol', 'mfa_verify', 'mfa_recover', 'mfa_remove', 'elevated_action', 'throttle')",
        name="action",
    ),
    CheckConstraint(
        "resource_type IN ('assignment', 'directory', 'roster', "
        "'user', 'patient', 'session', 'challenge', 'factor', 'consent', 'elevated')",
        name="resource_type",
    ),
    CheckConstraint(
        "(result = 'allow' AND actor_id IS NOT NULL AND reason_code = 'authorized') OR "
        "(result = 'deny' AND reason_code IN "
        "('unauthorized', 'validation_error', 'not_found', 'scope_changed', 'unavailable', "
        "'forbidden', 'conflict', 'expired', 'stale_revision', 'throttled', 'mfa_required', 'pending_review'))",
        name="decision",
    ),
    CheckConstraint(
        "action <> 'discovery' OR (clinic_id IS NULL AND branch_id IS NULL AND resource_id IS NULL)",
        name="discovery_without_scope",
    ),
    implicit_returning=False,
)


def record_decision(db: Connection, request_id: str, action: str, scope: AuditScope) -> None:
    db.execute(audit_logs.insert().values(
        actor_id=scope.actor_id, clinic_id=scope.clinic_id, branch_id=scope.branch_id,
        resource_type="roster" if action == "roster" else "directory",
        resource_id=scope.branch_id, request_id=request_id, action=action,
        result="allow", reason_code="authorized",
    ))


def record_denial(
    engine: Engine, request_id: str, action: str, reason: str, actor_id: UUID | None = None,
    verify_scope: Callable[[Connection], AuditScope | None] | None = None,
) -> None:
    """Call after releasing the lookup transaction and its connection."""
    with engine.begin() as db:
        scope = verify_scope(db) if verify_scope is not None else None
        db.execute(audit_logs.insert().values(
            actor_id=actor_id, request_id=request_id, action=action,
            resource_type="roster" if action == "roster" else "directory",
            clinic_id=scope.clinic_id if scope else None,
            branch_id=scope.branch_id if scope else None,
            resource_id=scope.branch_id if scope else None,
            result="deny", reason_code=reason,
        ))
