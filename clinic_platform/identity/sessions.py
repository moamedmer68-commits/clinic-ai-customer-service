"""Audience-bound revocable session management, CSRF/Origin checks, and device management."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hmac
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from clinic_platform.identity.audit import record_identity_allow, record_identity_deny
from clinic_platform.identity.crypto import token_digest

SESSION_COOKIE = "caredesk_session"
PRIVILEGED_AUDIENCES = frozenset({"staff", "platform"})
ALL_AUDIENCES = frozenset({"patient", "staff", "platform"})
PRIVILEGED_MFA_FRESH_SECONDS = 15 * 60

ERRORS = {
    "unauthorized": 401,
    "forbidden": 403,
    "mfa_required": 403,
    "pending_review": 403,
    "not_found": 404,
    "conflict": 409,
    "expired": 410,
    "stale_revision": 412,
    "validation_error": 422,
    "throttled": 429,
    "subscription_limit": 429,
    "unavailable": 503,
}


class IdentityError(Exception):
    def __init__(self, code: str, *, retry_after: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.status = ERRORS[code]
        self.retry_after = retry_after


@dataclass(frozen=True)
class ActiveSession:
    actor_id: UUID
    session_id: UUID
    audience: str
    auth_version: int
    mfa_at: datetime | None
    session_version: int
    csrf_digest: str | None
    last_seen_at: datetime
    expires_at: datetime


def utcnow(now: datetime | None = None) -> datetime:
    return now if now is not None else datetime.now(timezone.utc)


def bind_session_token(db: Connection, raw_token: str, *, expected_audience: str | None = None) -> None:
    digest = token_digest(raw_token)
    db.execute(
        text(
            "SELECT set_config('caredesk.session_token_digest', :digest, true), "
            "set_config('caredesk.audience', :audience, true)"
        ),
        {"digest": digest, "audience": expected_audience or ""},
    )


def resolve_session(
    db: Connection,
    raw_token: str | None,
    *,
    expected_audience: str | None = None,
    touch: bool = True,
) -> ActiveSession | None:
    if not raw_token or len(raw_token) > 256:
        return None
    bind_session_token(db, raw_token, expected_audience=expected_audience)
    row = db.execute(
        text(
            "SELECT actor_id, session_id, audience, auth_version, mfa_at, session_version, "
            "csrf_digest, last_seen_at, expires_at FROM account_session_identity()"
        )
    ).one_or_none()
    if row is None:
        return None
    if touch:
        db.execute(text("SELECT identity_touch_session()"))
    return ActiveSession(
        actor_id=row.actor_id,
        session_id=row.session_id,
        audience=row.audience,
        auth_version=int(row.auth_version),
        mfa_at=row.mfa_at,
        session_version=int(row.session_version),
        csrf_digest=row.csrf_digest,
        last_seen_at=row.last_seen_at,
        expires_at=row.expires_at,
    )


def verify_origin(origin_header: str | None, trusted_origins: frozenset[str]) -> None:
    if not origin_header or origin_header.rstrip("/") not in trusted_origins:
        raise IdentityError("forbidden")


def verify_csrf_and_origin(
    session: ActiveSession,
    csrf_header: str | None,
    origin_header: str | None,
    trusted_origins: frozenset[str],
) -> None:
    verify_origin(origin_header, trusted_origins)
    if not session.csrf_digest or not csrf_header:
        raise IdentityError("forbidden")
    if not hmac.compare_digest(token_digest(csrf_header), session.csrf_digest):
        raise IdentityError("forbidden")


def mask_device_label(label: str | None) -> str:
    if not label or not label.strip():
        return "Browser session"
    cleaned = label.strip()
    return cleaned[:48]


class _Denied(Exception):
    def __init__(self, code: str, *, actor_id: UUID | None = None, resource_id: UUID | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.actor_id = actor_id
        self.resource_id = resource_id


def logout_session(
    engine: Engine,
    *,
    raw_token: str | None,
    csrf_header: str | None,
    origin_header: str | None,
    trusted_origins: frozenset[str],
    request_id: str,
) -> None:
    try:
        with engine.begin() as db:
            session = resolve_session(db, raw_token, touch=False)
            if session is None:
                raise _Denied("unauthorized")
            try:
                verify_csrf_and_origin(session, csrf_header, origin_header, trusted_origins)
            except IdentityError as exc:
                raise _Denied(exc.code, actor_id=session.actor_id, resource_id=session.session_id) from exc
            db.execute(text("SELECT identity_revoke_my_session(:sid)"), {"sid": session.session_id})
            record_identity_allow(
                db, request_id=request_id, actor_id=session.actor_id, action="logout",
                resource_type="session", resource_id=session.session_id,
            )
    except _Denied as denied:
        record_identity_deny(
            engine, request_id=request_id, action="logout", resource_type="session",
            reason=denied.code, actor_id=denied.actor_id, resource_id=denied.resource_id,
        )
        raise IdentityError(denied.code) from None


def list_my_sessions(engine: Engine, *, raw_token: str | None, request_id: str) -> dict:
    try:
        with engine.begin() as db:
            session = resolve_session(db, raw_token, touch=True)
            if session is None:
                raise _Denied("unauthorized")
            rows = db.execute(
                text(
                    "SELECT id, audience, device_label, mfa_at, created_at, last_seen_at, expires_at "
                    "FROM sessions WHERE revoked_at IS NULL AND expires_at > statement_timestamp() "
                    "ORDER BY created_at DESC"
                )
            ).mappings().all()
            record_identity_allow(
                db, request_id=request_id, actor_id=session.actor_id, action="session_list",
                resource_type="session", resource_id=session.session_id,
            )
            return {
                "items": [
                    {
                        "id": str(row["id"]),
                        "audience": row["audience"],
                        "device_label": mask_device_label(row["device_label"]),
                        "current": row["id"] == session.session_id,
                        "mfa_verified": row["mfa_at"] is not None,
                        "created_at": row["created_at"].isoformat(),
                        "last_seen_at": row["last_seen_at"].isoformat(),
                        "expires_at": row["expires_at"].isoformat(),
                    }
                    for row in rows
                ],
                "request_id": request_id,
            }
    except _Denied as denied:
        record_identity_deny(
            engine, request_id=request_id, action="session_list", resource_type="session",
            reason=denied.code, actor_id=denied.actor_id,
        )
        raise IdentityError(denied.code) from None


def revoke_my_session(
    engine: Engine,
    *,
    raw_token: str | None,
    csrf_header: str | None,
    origin_header: str | None,
    trusted_origins: frozenset[str],
    target_session_id: UUID,
    request_id: str,
) -> bool:
    try:
        with engine.begin() as db:
            session = resolve_session(db, raw_token, touch=False)
            if session is None:
                raise _Denied("unauthorized")
            try:
                verify_csrf_and_origin(session, csrf_header, origin_header, trusted_origins)
            except IdentityError as exc:
                raise _Denied(exc.code, actor_id=session.actor_id) from exc
            revoked = bool(db.scalar(text("SELECT identity_revoke_my_session(:tid)"), {"tid": target_session_id}))
            if not revoked:
                # Indistinguishable 404 for both missing and foreign session IDs; do not copy foreign ID into audit.
                raise _Denied("not_found", actor_id=session.actor_id)
            record_identity_allow(
                db, request_id=request_id, actor_id=session.actor_id, action="session_revoke",
                resource_type="session", resource_id=target_session_id,
            )
            return target_session_id == session.session_id
    except _Denied as denied:
        record_identity_deny(
            engine, request_id=request_id, action="session_revoke", resource_type="session",
            reason=denied.code, actor_id=denied.actor_id,
        )
        raise IdentityError(denied.code) from None
