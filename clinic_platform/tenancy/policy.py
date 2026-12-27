"""Bind a verified actor and explicit workplace for one read transaction."""

import hashlib
import json
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from clinic_platform.identity.principal import Principal, bind_credential


@dataclass
class Scope:
    actor_id: UUID
    clinic_id: UUID | None
    branch_id: UUID | None
    revision: str


def authorize(
    db: Connection, principal: Principal, purpose: str,
    clinic_id: UUID | None = None, branch_id: UUID | None = None,
) -> Scope | None:
    """Apply the same live predicate used by the forced PostgreSQL policies."""
    valid_discovery = purpose == "discovery" and clinic_id is None and branch_id is None
    valid_roster = purpose == "roster" and clinic_id is not None and branch_id is not None
    bind_credential(db, principal.legacy_staff_id, principal.token_digest)
    _set_scope(
        db, purpose if valid_discovery or valid_roster else "",
        str(clinic_id) if valid_roster else "", str(branch_id) if valid_roster else "",
    )
    if not valid_discovery and not valid_roster:
        return None
    decision = db.execute(text(
        "SELECT i.*, ARRAY(SELECT to_jsonb(a) FROM directory_assignments() a "
        "ORDER BY a.clinic_id, a.branch_id, a.membership_id, a.grant_id, a.window_id) AS grants "
        "FROM directory_identity() i"
    )).mappings().one_or_none()
    if (
        decision is None or decision["actor_id"] != principal.actor_id
        or decision["session_id"] != principal.session_id
        or (valid_roster and not decision["grants"])
    ):
        _set_scope(db, "", "", "")
        return None
    payload = json.dumps(dict(decision), sort_keys=True, default=str, separators=(",", ":"))
    return Scope(principal.actor_id, clinic_id, branch_id, hashlib.sha256(payload.encode()).hexdigest())


def _set_scope(db: Connection, purpose: str, clinic: str, branch: str) -> None:
    db.execute(text(
        "SELECT set_config('caredesk.purpose', :purpose, true), "
        "set_config('caredesk.clinic_id', :clinic, true), "
        "set_config('caredesk.branch_id', :branch, true)"
    ), {"purpose": purpose, "clinic": clinic, "branch": branch})
