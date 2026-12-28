"""Optional patient MFA, mandatory privileged step-up, factor recovery, and elevation checks."""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Engine

from clinic_platform.identity.audit import record_identity_allow, record_identity_deny
from clinic_platform.identity.crypto import (
    generate_recovery_codes,
    generate_totp_secret,
    new_opaque_token,
    normalize_email,
    token_digest,
    verify_password,
    verify_totp,
)
from clinic_platform.identity.sessions import (
    ALL_AUDIENCES,
    PRIVILEGED_AUDIENCES,
    PRIVILEGED_MFA_FRESH_SECONDS,
    ActiveSession,
    IdentityError,
    _Denied,
    mask_device_label,
    resolve_session,
    utcnow,
    verify_csrf_and_origin,
)
from clinic_platform.identity.throttles import ThrottleLockedError, check_throttle, record_failure

MFA_ENROL_TTL_SECONDS = 10 * 60


def enrol_mfa(
    engine: Engine,
    *,
    raw_token: str | None,
    csrf_header: str | None,
    origin_header: str | None,
    trusted_origins: frozenset[str],
    request_id: str,
    now: datetime | None = None,
) -> dict:
    instant = utcnow(now)
    secret = generate_totp_secret()
    totp_ref = f"totp:{new_opaque_token(16)}"
    recovery_codes = generate_recovery_codes(6)
    recovery_refs = [f"rec:{token_digest(code)}" for code in recovery_codes]
    challenge_raw = new_opaque_token()

    try:
        with engine.begin() as db:
            session = resolve_session(db, raw_token, touch=True)
            if session is None:
                raise _Denied("unauthorized")
            try:
                verify_csrf_and_origin(session, csrf_header, origin_header, trusted_origins)
            except IdentityError as exc:
                raise _Denied(exc.code, actor_id=session.actor_id) from exc
            row = db.execute(
                text(
                    "SELECT factor_id, challenge_id, expires_at FROM identity_enrol_mfa("
                    ":totp_ref, :secret, :recovery_refs, :ch_digest, :ttl, :now)"
                ),
                {
                    "totp_ref": totp_ref,
                    "secret": secret,
                    "recovery_refs": recovery_refs,
                    "ch_digest": token_digest(challenge_raw),
                    "ttl": MFA_ENROL_TTL_SECONDS,
                    "now": instant,
                },
            ).one()
            record_identity_allow(
                db, request_id=request_id, actor_id=session.actor_id, action="mfa_enrol",
                resource_type="factor", resource_id=row.factor_id,
            )
    except _Denied as denied:
        record_identity_deny(
            engine, request_id=request_id, action="mfa_enrol", resource_type="factor",
            reason=denied.code, actor_id=denied.actor_id,
        )
        raise IdentityError(denied.code) from None

    return {
        "status": "pending_verification",
        "factor_id": str(row.factor_id),
        "kind": "totp",
        "audience": session.audience,
        "challenge_token": challenge_raw,
        "secret": secret,
        "recovery_codes": recovery_codes,
        "expires_at": row.expires_at.isoformat(),
        "request_id": request_id,
    }


def verify_mfa(
    engine: Engine,
    *,
    raw_token: str | None,
    csrf_header: str | None,
    origin_header: str | None,
    trusted_origins: frozenset[str],
    challenge_token: str | None,
    factor_id: UUID | None,
    code: str,
    expected_audience: str | None,
    device_label: str | None,
    request_id: str,
    origin_key: str,
    now: datetime | None = None,
) -> tuple[dict, str]:
    instant = utcnow(now)
    if expected_audience is not None and expected_audience not in ALL_AUDIENCES:
        raise IdentityError("validation_error")

    origin_bucket = token_digest(f"mfa_verify:origin:{origin_key}")
    try:
        check_throttle(engine, origin_bucket, now=instant)
    except ThrottleLockedError as exc:
        record_identity_deny(engine, request_id=request_id, action="throttle", resource_type="challenge", reason="throttled")
        raise IdentityError("throttled", retry_after=exc.retry_after_seconds) from exc

    session: ActiveSession | None = None
    challenge = None
    user_id: UUID
    audience: str
    confirm_factor_id: UUID | None = None
    old_session_id: UUID | None = None

    try:
        with engine.begin() as db:
            if raw_token:
                session = resolve_session(db, raw_token, touch=False)
                if session is None:
                    raise _Denied("unauthorized")
                try:
                    verify_csrf_and_origin(session, csrf_header, origin_header, trusted_origins)
                except IdentityError as exc:
                    raise _Denied(exc.code, actor_id=session.actor_id) from exc

            if challenge_token:
                challenge = db.execute(
                    text("SELECT * FROM identity_lookup_challenge(:digest)"),
                    {"digest": token_digest(challenge_token.strip())},
                ).mappings().one_or_none()
                if challenge is None:
                    raise _Denied("unauthorized", actor_id=session.actor_id if session else None)
                if (
                    challenge["used_at"] is not None
                    or challenge["revoked_at"] is not None
                    or challenge["expires_at"] <= instant
                    or challenge["attempts"] >= 5
                ):
                    raise _Denied("expired", actor_id=challenge["user_id"])
                if session is not None and (
                    session.actor_id != challenge["user_id"] or session.audience != challenge["audience"]
                ):
                    raise _Denied("forbidden", actor_id=session.actor_id)
                if expected_audience is not None and expected_audience != challenge["audience"]:
                    raise _Denied("forbidden", actor_id=challenge["user_id"])
                user_id = challenge["user_id"]
                audience = challenge["audience"]
                old_session_id = session.session_id if session else None
                include_unconfirmed = challenge["kind"] == "mfa_enrol"
            else:
                if session is None:
                    raise _Denied("unauthorized")
                if expected_audience is not None and expected_audience != session.audience:
                    raise _Denied("forbidden", actor_id=session.actor_id)
                user_id = session.actor_id
                audience = session.audience
                old_session_id = session.session_id
                include_unconfirmed = False

            factors = db.execute(
                text("SELECT factor_id, secret_payload, confirmed_at FROM identity_get_user_totp_factors(:uid, :inc)"),
                {"uid": user_id, "inc": include_unconfirmed},
            ).mappings().all()
    except _Denied as denied:
        record_identity_deny(
            engine, request_id=request_id, action="mfa_verify", resource_type="challenge",
            reason=denied.code, actor_id=denied.actor_id,
        )
        raise IdentityError(denied.code) from None

    matched_factor_id: UUID | None = None
    for f in factors:
        if factor_id is not None and f["factor_id"] != factor_id:
            continue
        if verify_totp(f["secret_payload"], code, timestamp=int(instant.timestamp())):
            matched_factor_id = f["factor_id"]
            if include_unconfirmed and f["confirmed_at"] is None:
                confirm_factor_id = f["factor_id"]
            break

    if matched_factor_id is None:
        exhausted = False
        if challenge is not None:
            with engine.begin() as db:
                attempts = int(db.scalar(
                    text("SELECT identity_increment_challenge_attempt(:cid)"),
                    {"cid": challenge["challenge_id"]},
                ))
                exhausted = attempts >= 5
        record_failure(engine, origin_bucket, max_attempts=20, window_minutes=15, lock_minutes=15, now=instant)
        reason = "expired" if exhausted else "unauthorized"
        record_identity_deny(
            engine, request_id=request_id, action="mfa_verify", resource_type="challenge",
            reason=reason, actor_id=user_id,
        )
        raise IdentityError(reason)

    new_raw_token = new_opaque_token()
    new_csrf_token = new_opaque_token(24)
    clean_device = mask_device_label(device_label)

    try:
        with engine.begin() as db:
            res = db.execute(
                text(
                    "SELECT outcome, new_session_id, expires_at, mfa_at FROM identity_complete_mfa_verify("
                    ":uid, :aud, :cid, :cfid, :old_sid, :token_digest, :csrf_digest, :device_label, :now)"
                ),
                {
                    "uid": user_id,
                    "aud": audience,
                    "cid": challenge["challenge_id"] if challenge else None,
                    "cfid": confirm_factor_id,
                    "old_sid": old_session_id,
                    "token_digest": token_digest(new_raw_token),
                    "csrf_digest": token_digest(new_csrf_token),
                    "device_label": clean_device,
                    "now": instant,
                },
            ).one()
            if res.outcome != "ok":
                err = "expired" if res.outcome == "expired" else "forbidden"
                raise _Denied(err, actor_id=user_id)
            record_identity_allow(
                db, request_id=request_id, actor_id=user_id, action="mfa_verify",
                resource_type="factor", resource_id=matched_factor_id,
            )
    except _Denied as denied:
        record_identity_deny(
            engine, request_id=request_id, action="mfa_verify", resource_type="challenge",
            reason=denied.code, actor_id=denied.actor_id,
        )
        raise IdentityError(denied.code) from None

    return {
        "status": "verified",
        "factor_id": str(matched_factor_id),
        "session": {
            "id": str(res.new_session_id),
            "audience": audience,
            "device_label": clean_device,
            "mfa_verified": True,
            "mfa_at": res.mfa_at.isoformat(),
            "expires_at": res.expires_at.isoformat(),
        },
        "csrf_token": new_csrf_token,
        "request_id": request_id,
    }, new_raw_token


def recover_mfa(
    engine: Engine,
    *,
    raw_token: str | None,
    csrf_header: str | None,
    origin_header: str | None,
    trusted_origins: frozenset[str],
    challenge_token: str | None,
    email: str | None,
    password: str | None,
    recovery_code: str,
    expected_audience: str | None,
    device_label: str | None,
    request_id: str,
    origin_key: str,
    now: datetime | None = None,
) -> tuple[dict, str]:
    instant = utcnow(now)
    if expected_audience is not None and expected_audience not in ALL_AUDIENCES:
        raise IdentityError("validation_error")

    origin_bucket = token_digest(f"mfa_recover:origin:{origin_key}")
    try:
        check_throttle(engine, origin_bucket, now=instant)
    except ThrottleLockedError as exc:
        record_identity_deny(engine, request_id=request_id, action="throttle", resource_type="factor", reason="throttled")
        raise IdentityError("throttled", retry_after=exc.retry_after_seconds) from exc

    if not recovery_code or not isinstance(recovery_code, str) or len(recovery_code.strip()) < 6:
        raise IdentityError("validation_error")

    session: ActiveSession | None = None
    challenge_id: UUID | None = None
    user_id: UUID
    audience: str

    try:
        with engine.begin() as db:
            if raw_token:
                session = resolve_session(db, raw_token, touch=False)
                if session is None:
                    raise _Denied("unauthorized")
                try:
                    verify_csrf_and_origin(session, csrf_header, origin_header, trusted_origins)
                except IdentityError as exc:
                    raise _Denied(exc.code, actor_id=session.actor_id) from exc

            if challenge_token:
                ch = db.execute(
                    text("SELECT * FROM identity_lookup_challenge(:digest)"),
                    {"digest": token_digest(challenge_token.strip())},
                ).mappings().one_or_none()
                if ch is None:
                    raise _Denied("unauthorized")
                if ch["used_at"] is not None or ch["revoked_at"] is not None or ch["expires_at"] <= instant or ch["attempts"] >= 5:
                    raise _Denied("expired", actor_id=ch["user_id"])
                if expected_audience is not None and expected_audience != ch["audience"]:
                    raise _Denied("forbidden", actor_id=ch["user_id"])
                challenge_id = ch["challenge_id"]
                user_id = ch["user_id"]
                audience = ch["audience"]
            elif email and password:
                try:
                    clean_email = normalize_email(email)
                except ValueError as exc:
                    raise _Denied("validation_error") from exc
                user = db.execute(
                    text("SELECT * FROM identity_lookup_login(:email)"),
                    {"email": clean_email},
                ).mappings().one_or_none()
                if user is None or not verify_password(password, user["password_hash"]) or user["status"] != "active":
                    raise _Denied("unauthorized")
                if expected_audience is not None and expected_audience != user["audience"]:
                    raise _Denied("forbidden", actor_id=user["user_id"])
                user_id = user["user_id"]
                audience = user["audience"]
            else:
                raise _Denied("unauthorized")
    except _Denied as denied:
        if denied.code == "unauthorized" and email and password:
            record_failure(engine, origin_bucket, max_attempts=10, now=instant)
        record_identity_deny(
            engine, request_id=request_id, action="mfa_recover", resource_type="factor",
            reason=denied.code, actor_id=denied.actor_id,
        )
        raise IdentityError(denied.code) from None

    code_ref = f"rec:{token_digest(recovery_code.strip().upper())}"
    new_raw_token = new_opaque_token()
    new_csrf_token = new_opaque_token(24)
    clean_device = mask_device_label(device_label)

    with engine.begin() as db:
        res = db.execute(
            text(
                "SELECT outcome, new_session_id, expires_at, mfa_at, remaining_codes "
                "FROM identity_consume_recovery_code("
                ":uid, :aud, :code_ref, :cid, :old_sid, :token_digest, :csrf_digest, :device_label, :now)"
            ),
            {
                "uid": user_id,
                "aud": audience,
                "code_ref": code_ref,
                "cid": challenge_id,
                "old_sid": session.session_id if session else None,
                "token_digest": token_digest(new_raw_token),
                "csrf_digest": token_digest(new_csrf_token),
                "device_label": clean_device,
                "now": instant,
            },
        ).one()
        if res.outcome == "ok":
            record_identity_allow(
                db, request_id=request_id, actor_id=user_id, action="mfa_recover",
                resource_type="factor", resource_id=res.new_session_id,
            )

    if res.outcome == "not_found":
        record_failure(engine, origin_bucket, max_attempts=10, now=instant)
        record_identity_deny(engine, request_id=request_id, action="mfa_recover", resource_type="factor", reason="unauthorized", actor_id=user_id)
        raise IdentityError("unauthorized")
    if res.outcome in ("used", "expired"):
        record_identity_deny(engine, request_id=request_id, action="mfa_recover", resource_type="factor", reason="expired", actor_id=user_id)
        raise IdentityError("expired")
    if res.outcome != "ok":
        record_identity_deny(engine, request_id=request_id, action="mfa_recover", resource_type="factor", reason="forbidden", actor_id=user_id)
        raise IdentityError("forbidden")

    return {
        "status": "recovered",
        "remaining_recovery_codes": int(res.remaining_codes),
        "session": {
            "id": str(res.new_session_id),
            "audience": audience,
            "device_label": clean_device,
            "mfa_verified": True,
            "mfa_at": res.mfa_at.isoformat(),
            "expires_at": res.expires_at.isoformat(),
        },
        "csrf_token": new_csrf_token,
        "request_id": request_id,
    }, new_raw_token


def remove_my_factor(
    engine: Engine,
    *,
    raw_token: str | None,
    csrf_header: str | None,
    origin_header: str | None,
    trusted_origins: frozenset[str],
    factor_id: UUID,
    request_id: str,
    now: datetime | None = None,
) -> None:
    instant = utcnow(now)
    try:
        with engine.begin() as db:
            session = resolve_session(db, raw_token, touch=True)
            if session is None:
                raise _Denied("unauthorized")
            try:
                verify_csrf_and_origin(session, csrf_header, origin_header, trusted_origins)
            except IdentityError as exc:
                raise _Denied(exc.code, actor_id=session.actor_id) from exc
            if session.audience in PRIVILEGED_AUDIENCES:
                if session.mfa_at is None or (instant - session.mfa_at) > timedelta(seconds=PRIVILEGED_MFA_FRESH_SECONDS):
                    raise _Denied("mfa_required", actor_id=session.actor_id)
            removed = bool(db.scalar(
                text("SELECT identity_remove_my_factor(:fid, :now)"),
                {"fid": factor_id, "now": instant},
            ))
            if not removed:
                raise _Denied("not_found", actor_id=session.actor_id)
            record_identity_allow(
                db, request_id=request_id, actor_id=session.actor_id, action="mfa_remove",
                resource_type="factor", resource_id=factor_id,
            )
    except _Denied as denied:
        record_identity_deny(
            engine, request_id=request_id, action="mfa_remove", resource_type="factor",
            reason=denied.code, actor_id=denied.actor_id,
        )
        raise IdentityError(denied.code) from None


def verify_elevated_action(
    engine: Engine,
    *,
    raw_token: str | None,
    csrf_header: str | None,
    origin_header: str | None,
    trusted_origins: frozenset[str],
    request_id: str,
    now: datetime | None = None,
) -> dict:
    instant = utcnow(now)
    try:
        with engine.begin() as db:
            session = resolve_session(db, raw_token, touch=True)
            if session is None:
                raise _Denied("unauthorized")
            try:
                verify_csrf_and_origin(session, csrf_header, origin_header, trusted_origins)
            except IdentityError as exc:
                raise _Denied(exc.code, actor_id=session.actor_id) from exc

            # Audience boundary: a patient session can NEVER substitute for a privileged action.
            if session.audience not in PRIVILEGED_AUDIENCES:
                raise _Denied("forbidden", actor_id=session.actor_id)

            has_factor = bool(db.scalar(text("SELECT identity_has_confirmed_mfa(:uid)"), {"uid": session.actor_id}))
            fresh_mfa = (
                session.mfa_at is not None
                and (instant - session.mfa_at) <= timedelta(seconds=PRIVILEGED_MFA_FRESH_SECONDS)
            )
            if not has_factor or not fresh_mfa:
                raise _Denied("mfa_required", actor_id=session.actor_id)

            record_identity_allow(
                db, request_id=request_id, actor_id=session.actor_id, action="elevated_action",
                resource_type="elevated", resource_id=session.session_id,
            )
            return {
                "status": "elevated_authorized",
                "audience": session.audience,
                "actor_id": str(session.actor_id),
                "mfa_at": session.mfa_at.isoformat(),
                "request_id": request_id,
            }
    except _Denied as denied:
        record_identity_deny(
            engine, request_id=request_id, action="elevated_action", resource_type="elevated",
            reason=denied.code, actor_id=denied.actor_id,
        )
        raise IdentityError(denied.code) from None
