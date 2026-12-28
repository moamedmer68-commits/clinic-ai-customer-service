"""Single-use atomic password recovery and authenticated password change (Feature 003)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Engine

from clinic_platform.identity.audit import record_identity_allow, record_identity_deny
from clinic_platform.identity.crypto import (
    hash_password,
    new_opaque_token,
    normalize_email,
    token_digest,
    validate_password_policy,
    verify_password,
)
from clinic_platform.identity.sessions import (
    IdentityError,
    _Denied,
    resolve_session,
    utcnow,
    verify_csrf_and_origin,
)
from clinic_platform.identity.throttles import ThrottleLockedError, check_throttle, record_failure

RESET_TTL_SECONDS = 15 * 60
ResetNotifier = Callable[[str, str, int], None]


def request_password_reset(
    engine: Engine,
    notifier: ResetNotifier | None,
    *,
    email: str,
    locale: str,
    request_id: str,
    origin_key: str,
    now: datetime | None = None,
) -> dict:
    instant = utcnow(now)
    try:
        clean_email = normalize_email(email)
    except ValueError as exc:
        record_identity_deny(engine, request_id=request_id, action="reset_request", resource_type="challenge", reason="validation_error")
        raise IdentityError("validation_error") from exc

    email_bucket = token_digest(f"reset_req:email:{clean_email}")
    origin_bucket = token_digest(f"reset_req:origin:{origin_key}")
    try:
        check_throttle(engine, email_bucket, now=instant)
        check_throttle(engine, origin_bucket, now=instant)
    except ThrottleLockedError as exc:
        record_identity_deny(engine, request_id=request_id, action="throttle", resource_type="challenge", reason="throttled")
        raise IdentityError("throttled", retry_after=exc.retry_after_seconds) from exc

    # Fail closed with 503 when delivery provider is unconfigured; never issue a bypass or enumerate accounts.
    if notifier is None:
        record_identity_deny(engine, request_id=request_id, action="reset_request", resource_type="challenge", reason="unavailable")
        raise IdentityError("unavailable")

    record_failure(engine, email_bucket, max_attempts=5, window_minutes=15, lock_minutes=15, now=instant)
    record_failure(engine, origin_bucket, max_attempts=100, window_minutes=15, lock_minutes=15, now=instant)

    raw_token: str | None = None
    with engine.begin() as db:
        user = db.execute(
            text("SELECT user_id, status, audience, legacy_review_status FROM identity_lookup_login(:email)"),
            {"email": clean_email},
        ).mappings().one_or_none()
        if user is not None and user["status"] == "active" and user["legacy_review_status"] in (None, "approved"):
            raw_token = new_opaque_token()
            ch = db.execute(
                text(
                    "SELECT challenge_id, expires_at FROM identity_create_challenge("
                    ":uid, 'reset', :aud, :digest, :ttl, :now)"
                ),
                {
                    "uid": user["user_id"],
                    "aud": user["audience"],
                    "digest": token_digest(raw_token),
                    "ttl": RESET_TTL_SECONDS,
                    "now": instant,
                },
            ).one()
            record_identity_allow(
                db, request_id=request_id, actor_id=user["user_id"], action="reset_request",
                resource_type="challenge", resource_id=ch.challenge_id,
            )

    if raw_token is not None:
        try:
            notifier(clean_email, raw_token, RESET_TTL_SECONDS)
        except Exception as exc:
            record_identity_deny(engine, request_id=request_id, action="reset_request", resource_type="challenge", reason="unavailable")
            raise IdentityError("unavailable") from exc
    else:
        # Record minimal audit entry for unknown-account request without storing or disclosing email.
        record_identity_deny(engine, request_id=request_id, action="reset_request", resource_type="challenge", reason="not_found")

    message = (
        "إذا كان البريد الإلكتروني مطابقًا لحساب مؤهّل، فقد تم إرسال تعليمات الاسترداد."
        if locale == "ar-EG"
        else "If an eligible account matches that email, recovery instructions have been sent."
    )
    return {"status": "accepted", "message": message, "request_id": request_id}


def confirm_password_reset(
    engine: Engine,
    *,
    raw_token: str,
    new_password: str,
    request_id: str,
    origin_key: str,
    now: datetime | None = None,
) -> dict:
    instant = utcnow(now)
    origin_bucket = token_digest(f"reset_confirm:origin:{origin_key}")
    try:
        check_throttle(engine, origin_bucket, now=instant)
    except ThrottleLockedError as exc:
        record_identity_deny(engine, request_id=request_id, action="throttle", resource_type="challenge", reason="throttled")
        raise IdentityError("throttled", retry_after=exc.retry_after_seconds) from exc

    if not raw_token or not isinstance(raw_token, str) or len(raw_token) > 256:
        record_identity_deny(engine, request_id=request_id, action="reset_confirm", resource_type="challenge", reason="validation_error")
        raise IdentityError("validation_error")
    try:
        validate_password_policy(new_password)
    except ValueError as exc:
        record_identity_deny(engine, request_id=request_id, action="reset_confirm", resource_type="challenge", reason="validation_error")
        raise IdentityError("validation_error") from exc

    new_hash = hash_password(new_password)
    digest = token_digest(raw_token.strip())

    outcome: str
    actor_id: UUID | None
    with engine.begin() as db:
        row = db.execute(
            text("SELECT outcome, user_id, new_auth_version FROM identity_consume_reset(:digest, :hash, :now)"),
            {"digest": digest, "hash": new_hash, "now": instant},
        ).one()
        outcome = row.outcome
        actor_id = row.user_id
        if outcome == "ok":
            record_identity_allow(
                db, request_id=request_id, actor_id=actor_id, action="reset_confirm",
                resource_type="user", resource_id=actor_id,
            )

    if outcome == "not_found":
        record_failure(engine, origin_bucket, max_attempts=100, window_minutes=15, lock_minutes=15, now=instant)
        record_identity_deny(engine, request_id=request_id, action="reset_confirm", resource_type="challenge", reason="unauthorized")
        raise IdentityError("unauthorized")
    if outcome == "expired":
        record_identity_deny(
            engine, request_id=request_id, action="reset_confirm", resource_type="challenge",
            reason="expired", actor_id=actor_id,
        )
        raise IdentityError("expired")
    if outcome == "forbidden":
        record_identity_deny(
            engine, request_id=request_id, action="reset_confirm", resource_type="user",
            reason="forbidden", actor_id=actor_id,
        )
        raise IdentityError("forbidden")

    return {"status": "password_reset", "request_id": request_id}


def change_my_password(
    engine: Engine,
    *,
    raw_token: str | None,
    csrf_header: str | None,
    origin_header: str | None,
    trusted_origins: frozenset[str],
    current_password: str,
    new_password: str,
    request_id: str,
    now: datetime | None = None,
) -> tuple[dict, str]:
    instant = utcnow(now)
    try:
        validate_password_policy(new_password)
    except ValueError as exc:
        raise IdentityError("validation_error") from exc

    new_hash = hash_password(new_password)
    new_raw_token = new_opaque_token()
    new_csrf_token = new_opaque_token(24)

    try:
        with engine.begin() as db:
            session = resolve_session(db, raw_token, touch=False)
            if session is None:
                raise _Denied("unauthorized")
            try:
                verify_csrf_and_origin(session, csrf_header, origin_header, trusted_origins)
            except IdentityError as exc:
                raise _Denied(exc.code, actor_id=session.actor_id) from exc
            stored_hash = db.scalar(text("SELECT identity_password_hash_for_self()"))
            if not verify_password(current_password, stored_hash):
                raise _Denied("unauthorized", actor_id=session.actor_id)

            row = db.execute(
                text(
                    "SELECT outcome, new_session_id, new_auth_version, expires_at "
                    "FROM identity_change_my_password(:new_hash, :token_digest, :csrf_digest, :now)"
                ),
                {
                    "new_hash": new_hash,
                    "token_digest": token_digest(new_raw_token),
                    "csrf_digest": token_digest(new_csrf_token),
                    "now": instant,
                },
            ).one()
            if row.outcome != "ok":
                raise _Denied("unauthorized", actor_id=session.actor_id)
            record_identity_allow(
                db, request_id=request_id, actor_id=session.actor_id, action="password_change",
                resource_type="user", resource_id=session.actor_id,
            )
    except _Denied as denied:
        record_identity_deny(
            engine, request_id=request_id, action="password_change", resource_type="user",
            reason=denied.code, actor_id=denied.actor_id,
        )
        raise IdentityError(denied.code) from None

    return {
        "status": "password_changed",
        "session": {
            "id": str(row.new_session_id),
            "audience": session.audience,
            "mfa_verified": session.mfa_at is not None,
            "expires_at": row.expires_at.isoformat(),
        },
        "csrf_token": new_csrf_token,
        "request_id": request_id,
    }, new_raw_token
