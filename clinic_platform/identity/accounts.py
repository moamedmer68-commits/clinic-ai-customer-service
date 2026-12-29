"""Patient self-registration, login, legacy review preservation, and self-only profile operations."""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from clinic_platform.identity.audit import record_identity_allow, record_identity_deny
from clinic_platform.identity.crypto import (
    hash_password,
    new_opaque_token,
    normalize_e164_phone,
    normalize_email,
    token_digest,
    validate_password_policy,
    verify_legacy_pbkdf2,
    verify_password,
)
from clinic_platform.identity.sessions import (
    ALL_AUDIENCES,
    IdentityError,
    _Denied,
    mask_device_label,
    resolve_session,
    utcnow,
    verify_csrf_and_origin,
)
from clinic_platform.identity.throttles import ThrottleLockedError, check_throttle, clear_throttle, record_failure

MFA_CHALLENGE_TTL_SECONDS = 5 * 60


def _verify_stored_or_legacy_password(
    engine: Engine,
    user_id: UUID,
    password: str,
    stored_hash: str | None,
    legacy_patient_account_id: int | None,
    legacy_sessions,
) -> bool:
    if stored_hash:
        if stored_hash.startswith("legacy_pbkdf2$"):
            parts = stored_hash.split("$")
            if len(parts) == 3 and verify_legacy_pbkdf2(password, parts[1], parts[2]):
                with engine.begin() as db:
                    db.execute(
                        text("SELECT identity_rehash_password(:uid, :new_hash)"),
                        {"uid": user_id, "new_hash": hash_password(password)},
                    )
                return True
            return False
        return verify_password(password, stored_hash)

    if legacy_patient_account_id is not None and legacy_sessions is not None:
        from patient_accounts import PatientAccount

        with legacy_sessions() as legacy_db:
            legacy = legacy_db.get(PatientAccount, legacy_patient_account_id)
            if legacy is not None and verify_legacy_pbkdf2(password, legacy.password_salt, legacy.password_hash):
                with engine.begin() as db:
                    db.execute(
                        text("SELECT identity_rehash_password(:uid, :new_hash)"),
                        {"uid": user_id, "new_hash": hash_password(password)},
                    )
                return True
    return False


def register_patient(
    engine: Engine,
    *,
    display_name: str,
    email: str,
    password: str,
    phone: str | None,
    locale: str,
    birth_date: date | None,
    accept_terms: bool,
    policy_version: str,
    device_label: str | None,
    request_id: str,
    origin_key: str,
    now: datetime | None = None,
) -> tuple[dict, str]:
    instant = utcnow(now)
    origin_bucket = token_digest(f"register:origin:{origin_key}")
    try:
        check_throttle(engine, origin_bucket, now=instant)
    except ThrottleLockedError as exc:
        record_identity_deny(engine, request_id=request_id, action="throttle", resource_type="user", reason="throttled")
        raise IdentityError("throttled", retry_after=exc.retry_after_seconds) from exc

    if not accept_terms or not display_name or not display_name.strip() or locale not in {"ar-EG", "en-EG"}:
        record_identity_deny(engine, request_id=request_id, action="register", resource_type="user", reason="validation_error")
        raise IdentityError("validation_error")
    try:
        clean_email = normalize_email(email)
        clean_phone = normalize_e164_phone(phone)
        validate_password_policy(password)
    except ValueError as exc:
        record_identity_deny(engine, request_id=request_id, action="register", resource_type="user", reason="validation_error")
        raise IdentityError("validation_error") from exc

    clean_name = display_name.strip()
    clean_device = mask_device_label(device_label)
    clean_policy = (policy_version or "v1").strip()
    if not clean_policy:
        raise IdentityError("validation_error")

    pw_hash = hash_password(password)
    raw_token = new_opaque_token()
    csrf_token = new_opaque_token(24)
    proof = token_digest(f"terms:{clean_policy}:{clean_email}:{instant.isoformat()}")

    try:
        with engine.begin() as db:
            row = db.execute(
                text(
                    "SELECT user_id, patient_id, session_id, user_version, patient_version, expires_at "
                    "FROM identity_register_patient("
                    ":display_name, :email, :phone, :password_hash, :locale, :birth_date, "
                    ":policy_version, :proof_digest, :token_digest, :csrf_digest, :device_label, :now)"
                ),
                {
                    "display_name": clean_name,
                    "email": clean_email,
                    "phone": clean_phone,
                    "password_hash": pw_hash,
                    "locale": locale,
                    "birth_date": birth_date,
                    "policy_version": clean_policy,
                    "proof_digest": proof,
                    "token_digest": token_digest(raw_token),
                    "csrf_digest": token_digest(csrf_token),
                    "device_label": clean_device,
                    "now": instant,
                },
            ).one()
            record_identity_allow(
                db, request_id=request_id, actor_id=row.user_id, action="register",
                resource_type="user", resource_id=row.user_id,
            )
    except IntegrityError as exc:
        record_failure(engine, origin_bucket, max_attempts=10, window_minutes=15, lock_minutes=15, now=instant)
        record_identity_deny(engine, request_id=request_id, action="register", resource_type="user", reason="conflict")
        raise IdentityError("conflict") from exc

    payload = {
        "user": {
            "id": str(row.user_id),
            "display_name": clean_name,
            "email": clean_email,
            "phone": clean_phone,
            "locale": locale,
            "status": "active",
            "audience": "patient",
            "version": int(row.user_version),
            "mfa_enabled": False,
        },
        "patient": {
            "id": str(row.patient_id),
            "display_name": clean_name,
            "birth_date": birth_date.isoformat() if birth_date else None,
            "status": "active",
            "version": int(row.patient_version),
        },
        "session": {
            "id": str(row.session_id),
            "audience": "patient",
            "device_label": clean_device,
            "expires_at": row.expires_at.isoformat(),
            "mfa_verified": False,
        },
        "csrf_token": csrf_token,
        "request_id": request_id,
    }
    return payload, raw_token


def login_account(
    engine: Engine,
    legacy_sessions,
    *,
    email: str,
    password: str,
    audience: str | None,
    device_label: str | None,
    request_id: str,
    origin_key: str,
    now: datetime | None = None,
) -> tuple[int, dict, str | None]:
    instant = utcnow(now)
    if audience is not None and audience not in ALL_AUDIENCES:
        record_identity_deny(engine, request_id=request_id, action="login", resource_type="session", reason="validation_error")
        raise IdentityError("validation_error")
    try:
        clean_email = normalize_email(email)
    except ValueError as exc:
        record_identity_deny(engine, request_id=request_id, action="login", resource_type="session", reason="validation_error")
        raise IdentityError("validation_error") from exc

    email_bucket = token_digest(f"login:email:{clean_email}")
    origin_bucket = token_digest(f"login:origin:{origin_key}")
    try:
        check_throttle(engine, email_bucket, now=instant)
        check_throttle(engine, origin_bucket, now=instant)
    except ThrottleLockedError as exc:
        record_identity_deny(engine, request_id=request_id, action="throttle", resource_type="session", reason="throttled")
        raise IdentityError("throttled", retry_after=exc.retry_after_seconds) from exc

    with engine.begin() as db:
        user = db.execute(
            text("SELECT * FROM identity_lookup_login(:email)"),
            {"email": clean_email},
        ).mappings().one_or_none()

    if user is None:
        record_failure(engine, email_bucket, now=instant)
        record_failure(engine, origin_bucket, max_attempts=20, now=instant)
        record_identity_deny(engine, request_id=request_id, action="login", resource_type="session", reason="unauthorized")
        raise IdentityError("unauthorized")

    verified = _verify_stored_or_legacy_password(
        engine, user["user_id"], password, user["password_hash"],
        user["legacy_patient_account_id"], legacy_sessions,
    )
    if not verified:
        record_failure(engine, email_bucket, now=instant)
        record_failure(engine, origin_bucket, max_attempts=20, now=instant)
        record_identity_deny(
            engine, request_id=request_id, action="login", resource_type="session",
            reason="unauthorized", actor_id=user["user_id"],
        )
        raise IdentityError("unauthorized")

    if user["legacy_review_status"] == "pending_review":
        record_identity_deny(
            engine, request_id=request_id, action="login", resource_type="user",
            reason="pending_review", actor_id=user["user_id"],
        )
        raise IdentityError("pending_review")

    if user["status"] != "active" or (user["legacy_review_status"] not in (None, "approved")):
        record_identity_deny(
            engine, request_id=request_id, action="login", resource_type="user",
            reason="forbidden", actor_id=user["user_id"],
        )
        raise IdentityError("forbidden")

    target_audience = audience or user["audience"]
    if target_audience != user["audience"]:
        record_identity_deny(
            engine, request_id=request_id, action="login", resource_type="session",
            reason="forbidden", actor_id=user["user_id"],
        )
        raise IdentityError("forbidden")

    clear_throttle(engine, email_bucket)
    clean_device = mask_device_label(device_label)

    if user["has_confirmed_mfa"]:
        challenge_raw = new_opaque_token()
        with engine.begin() as db:
            ch = db.execute(
                text(
                    "SELECT challenge_id, expires_at FROM identity_create_challenge("
                    ":uid, 'mfa_step_up', :aud, :digest, :ttl, :now)"
                ),
                {
                    "uid": user["user_id"],
                    "aud": target_audience,
                    "digest": token_digest(challenge_raw),
                    "ttl": MFA_CHALLENGE_TTL_SECONDS,
                    "now": instant,
                },
            ).one()
            record_identity_allow(
                db, request_id=request_id, actor_id=user["user_id"], action="login",
                resource_type="challenge", resource_id=ch.challenge_id,
            )
        return 202, {
            "status": "mfa_required",
            "audience": target_audience,
            "challenge_token": challenge_raw,
            "methods": ["totp", "recovery_code"],
            "expires_at": ch.expires_at.isoformat(),
            "request_id": request_id,
        }, None

    raw_token = new_opaque_token()
    csrf_token = new_opaque_token(24)
    with engine.begin() as db:
        sess = db.execute(
            text(
                "SELECT session_id, auth_version, expires_at FROM identity_create_session("
                ":uid, :aud, :token_digest, :csrf_digest, :device_label, NULL, :now)"
            ),
            {
                "uid": user["user_id"],
                "aud": target_audience,
                "token_digest": token_digest(raw_token),
                "csrf_digest": token_digest(csrf_token),
                "device_label": clean_device,
                "now": instant,
            },
        ).one()
        record_identity_allow(
            db, request_id=request_id, actor_id=user["user_id"], action="login",
            resource_type="session", resource_id=sess.session_id,
        )

    return 200, {
        "status": "authenticated",
        "user": {
            "id": str(user["user_id"]),
            "display_name": user["display_name"],
            "email": user["email"],
            "phone": user["phone"],
            "locale": user["locale"],
            "status": user["status"],
            "audience": target_audience,
            "version": int(user["user_version"]),
            "mfa_enabled": False,
        },
        "session": {
            "id": str(sess.session_id),
            "audience": target_audience,
            "device_label": clean_device,
            "expires_at": sess.expires_at.isoformat(),
            "mfa_verified": False,
        },
        "csrf_token": csrf_token,
        "request_id": request_id,
    }, raw_token


def get_my_profile(engine: Engine, *, raw_token: str | None, request_id: str) -> tuple[dict, str]:
    try:
        with engine.begin() as db:
            session = resolve_session(db, raw_token, touch=True)
            if session is None:
                raise _Denied("unauthorized")
            user_row = db.execute(
                text(
                    "SELECT id, display_name, email, phone, locale, status, audience, version, verified_at "
                    "FROM users"
                )
            ).mappings().one_or_none()
            if user_row is None:
                raise _Denied("unauthorized", actor_id=session.actor_id)
            patient_row = db.execute(
                text("SELECT id, display_name, birth_date, status, version FROM patients")
            ).mappings().one_or_none()
            factors = db.execute(
                text(
                    "SELECT id, kind, confirmed_at FROM auth_factors "
                    "WHERE revoked_at IS NULL AND confirmed_at IS NOT NULL ORDER BY created_at"
                )
            ).mappings().all()
            record_identity_allow(
                db, request_id=request_id, actor_id=session.actor_id, action="profile_read",
                resource_type="user", resource_id=session.actor_id,
            )
            mfa_enabled = any(f["kind"] == "totp" for f in factors)
            body = {
                "user": {
                    "id": str(user_row["id"]),
                    "display_name": user_row["display_name"],
                    "email": user_row["email"],
                    "phone": user_row["phone"],
                    "locale": user_row["locale"],
                    "status": user_row["status"],
                    "audience": user_row["audience"],
                    "version": int(user_row["version"]),
                    "mfa_enabled": mfa_enabled,
                },
                "patient": (
                    {
                        "id": str(patient_row["id"]),
                        "display_name": patient_row["display_name"],
                        "birth_date": patient_row["birth_date"].isoformat() if patient_row["birth_date"] else None,
                        "status": patient_row["status"],
                        "version": int(patient_row["version"]),
                    }
                    if patient_row is not None
                    else None
                ),
                "session": {
                    "id": str(session.session_id),
                    "audience": session.audience,
                    "mfa_verified": session.mfa_at is not None,
                    "expires_at": session.expires_at.isoformat(),
                },
                "factors": [
                    {"id": str(f["id"]), "kind": f["kind"], "confirmed_at": f["confirmed_at"].isoformat()}
                    for f in factors
                    if f["kind"] != "recovery_code"
                ],
                "request_id": request_id,
            }
            return body, f'"{int(user_row["version"])}"'
    except _Denied as denied:
        record_identity_deny(
            engine, request_id=request_id, action="profile_read", resource_type="user",
            reason=denied.code, actor_id=denied.actor_id,
        )
        raise IdentityError(denied.code) from None


def update_my_profile(
    engine: Engine,
    *,
    raw_token: str | None,
    csrf_header: str | None,
    origin_header: str | None,
    trusted_origins: frozenset[str],
    expected_version: int,
    display_name: str | None,
    phone: str | None,
    phone_set: bool,
    locale: str | None,
    birth_date: date | None,
    birth_date_set: bool,
    request_id: str,
) -> tuple[dict, str]:
    clean_name: str | None = None
    if display_name is not None:
        clean_name = display_name.strip()
        if not clean_name:
            raise IdentityError("validation_error")
    if locale is not None and locale not in {"ar-EG", "en-EG"}:
        raise IdentityError("validation_error")
    clean_phone: str | None = None
    if phone_set:
        try:
            clean_phone = normalize_e164_phone(phone)
        except ValueError as exc:
            raise IdentityError("validation_error") from exc

    try:
        with engine.begin() as db:
            session = resolve_session(db, raw_token, touch=True)
            if session is None:
                raise _Denied("unauthorized")
            try:
                verify_csrf_and_origin(session, csrf_header, origin_header, trusted_origins)
            except IdentityError as exc:
                raise _Denied(exc.code, actor_id=session.actor_id) from exc
            result = db.execute(
                text(
                    "SELECT outcome, user_version, patient_version FROM identity_update_my_profile("
                    ":expected_version, :display_name, :phone, :phone_set, :locale, :birth_date, :birth_date_set)"
                ),
                {
                    "expected_version": expected_version,
                    "display_name": clean_name,
                    "phone": clean_phone,
                    "phone_set": phone_set,
                    "locale": locale,
                    "birth_date": birth_date,
                    "birth_date_set": birth_date_set,
                },
            ).one()
            if result.outcome == "stale_revision":
                raise _Denied("stale_revision", actor_id=session.actor_id, resource_id=session.actor_id)
            if result.outcome != "ok":
                raise _Denied("unauthorized", actor_id=session.actor_id)
            record_identity_allow(
                db, request_id=request_id, actor_id=session.actor_id, action="profile_update",
                resource_type="user", resource_id=session.actor_id,
            )
    except _Denied as denied:
        record_identity_deny(
            engine, request_id=request_id, action="profile_update", resource_type="user",
            reason=denied.code, actor_id=denied.actor_id, resource_id=denied.resource_id,
        )
        raise IdentityError(denied.code) from None

    return get_my_profile(engine, raw_token=raw_token, request_id=request_id)
