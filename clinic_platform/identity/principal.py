"""Resolve directory principals through the named legacy or staff cookie credential."""

import hmac
import os
import re
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from clinic_platform.identity.crypto import token_digest as account_token_digest
from support import staff_auth


@dataclass(frozen=True)
class Principal:
    actor_id: UUID
    session_id: UUID
    legacy_staff_id: int | None
    token_digest: str = field(repr=False)


def bind_credential(db: Connection, legacy_staff_id: int | None, token_digest: str) -> None:
    if legacy_staff_id is None:
        db.execute(text(
            "SELECT set_config('caredesk.directory_credential', 'staff_cookie', true), "
            "set_config('caredesk.audience', 'staff', true), "
            "set_config('caredesk.session_token_digest', :token_digest, true)"
        ), {"token_digest": token_digest})
        return
    db.execute(text(
        "SELECT set_config('caredesk.legacy_staff_id', :staff_id, true), "
        "set_config('caredesk.token_digest', :token_digest, true), "
        "set_config('caredesk.directory_credential', '', true)"
    ), {"staff_id": str(legacy_staff_id), "token_digest": token_digest})


def resolve_principal(db: Connection, legacy_sessions, token: str, *, staff_cookie: bool = False) -> Principal | None:
    if not token or not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", token):
        return None
    if any(hmac.compare_digest(token.encode(), os.getenv(name, "").strip().encode())
           for name in ("STAFF_REVIEW_TOKEN", "API_ACCESS_TOKEN")):
        return None
    legacy_staff_id = None
    if staff_cookie:
        token_digest = account_token_digest(token)
    else:
        with legacy_sessions() as legacy_db:
            account = staff_auth.identify(legacy_db, token)
            if account is None:
                return None
            legacy_staff_id = account.id
        token_digest = staff_auth.digest(token)
    bind_credential(db, legacy_staff_id, token_digest)
    identity = db.execute(text("SELECT actor_id, session_id FROM directory_identity()")).one_or_none()
    if identity is None:
        return None
    return Principal(identity.actor_id, identity.session_id, legacy_staff_id, token_digest)
