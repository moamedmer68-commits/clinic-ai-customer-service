"""Append limited decision evidence in a dedicated transaction."""

from uuid import UUID, uuid4

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from deployment.rehearsal.database import check_connection, inferred_schema, set_scope
from deployment.rehearsal.schema import audit, verify_scope


def record_decision(
    engine: Engine, *, actor: UUID, request_id: UUID, action: str, result: str, reason: str,
    clinic: UUID | None = None, branch: UUID | None = None, revision: str | None = None,
    batch_id: UUID | None = None,
) -> None:
    try:
        schema = inferred_schema(engine, "audit")
        with engine.begin() as connection:
            check_connection(connection, schema, "audit")
            if result == "allow":
                if clinic is None or branch is None or revision is None or batch_id is None:
                    raise ValueError("scope_unavailable")
                set_scope(connection, actor, clinic, branch, revision)
                verify_scope(connection, "audit")
            else:
                clinic = branch = batch_id = None
            connection.execute(audit.insert().values(
                id=uuid4(), actor_id=actor, request_id=request_id, action=action, result=result,
                reason_code=reason, clinic_id=clinic, branch_id=branch,
                resource_type="synthetic_batch", resource_id=batch_id,
            ))
    except (PermissionError, SQLAlchemyError, ValueError) as error:
        raise RuntimeError("audit_unavailable") from error
