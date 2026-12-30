"""Default-off HTTP boundary for Feature 003 (Secure account lifecycle)."""

from __future__ import annotations

from datetime import date
import logging
import os
import re
from uuid import UUID

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import ArgumentError, SQLAlchemyError

from clinic_platform.identity.accounts import get_my_profile, login_account, register_patient, update_my_profile
from clinic_platform.identity.audit import AuditUnavailableError, record_identity_deny
from clinic_platform.identity.mfa import enrol_mfa, recover_mfa, remove_my_factor, verify_elevated_action, verify_mfa
from clinic_platform.identity.recovery import ResetNotifier, change_my_password, confirm_password_reset, request_password_reset
from clinic_platform.identity.sessions import (
    SESSION_COOKIE,
    IdentityError,
    list_my_sessions,
    logout_session,
    revoke_my_session,
)
from support.api_common import error_response

router = APIRouter()
logger = logging.getLogger(__name__)

OVERRIDE_HEADERS = frozenset({
    "x-api-key", "x-clinic-id", "x-branch-id", "x-role", "x-user-id",
    "x-actor-id", "x-membership-id", "x-staff-id", "x-permissions",
    "x-audience", "x-mfa-verified",
})

MESSAGES = {
    "unauthorized": ("Authentication required", "يلزم تسجيل الدخول"),
    "forbidden": ("Access denied", "الوصول غير مسموح"),
    "mfa_required": ("Second-factor verification required", "يلزم التحقّق بخطوة ثانية"),
    "pending_review": ("Account is awaiting clinic review", "الحساب بانتظار مراجعة العيادة"),
    "not_found": ("Unavailable", "غير متاح"),
    "conflict": ("An account with this email already exists", "يوجد حساب بهذا البريد الإلكتروني بالفعل"),
    "expired": ("Verification proof has expired or was already used", "انتهت صلاحية رمز التحقّق أو تم استخدامه بالفعل"),
    "stale_revision": ("Profile was updated elsewhere; reload and retry", "تم تحديث الملف في مكان آخر؛ أعد التحميل وحاول مجددًا"),
    "validation_error": ("Invalid request", "طلب غير صالح"),
    "throttled": ("Too many attempts; try again later", "محاولات كثيرة؛ حاول مجددًا لاحقًا"),
    "subscription_limit": ("This clinic has reached its current subscription allowance.", "العيادة وصلت للحد المسموح في الاشتراك الحالي."),
    "unavailable": ("Service unavailable", "الخدمة غير متاحة"),
}


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterBody(StrictModel):
    display_name: str = Field(min_length=1, max_length=160)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=128)
    phone: str | None = Field(default=None, max_length=24)
    locale: str = Field(default="ar-EG")
    birth_date: date | None = None
    accept_terms: bool = True
    policy_version: str = Field(default="v1", max_length=32)
    device_label: str | None = Field(default=None, max_length=128)


class LoginBody(StrictModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)
    audience: str | None = None
    device_label: str | None = Field(default=None, max_length=128)


class ResetRequestBody(StrictModel):
    email: str = Field(min_length=3, max_length=254)


class ResetConfirmBody(StrictModel):
    token: str = Field(min_length=8, max_length=256)
    new_password: str = Field(min_length=12, max_length=128)


class ProfilePatchBody(StrictModel):
    display_name: str | None = Field(default=None, max_length=160)
    phone: str | None = Field(default=None, max_length=24)
    locale: str | None = None
    birth_date: date | None = None


class ChangePasswordBody(StrictModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class MfaEnrolBody(StrictModel):
    kind: str = Field(default="totp")


class MfaVerifyBody(StrictModel):
    challenge_token: str | None = Field(default=None, max_length=256)
    factor_id: UUID | None = None
    code: str = Field(min_length=6, max_length=16)
    audience: str | None = None
    device_label: str | None = Field(default=None, max_length=128)


class MfaRecoverBody(StrictModel):
    challenge_token: str | None = Field(default=None, max_length=256)
    email: str | None = Field(default=None, max_length=254)
    password: str | None = Field(default=None, max_length=128)
    recovery_code: str = Field(min_length=6, max_length=64)
    audience: str | None = None
    device_label: str | None = Field(default=None, max_length=128)


class AccountLifecycleService:
    def __init__(
        self,
        engine: Engine,
        legacy_sessions,
        *,
        trusted_origins: frozenset[str],
        cookie_secure: bool,
        reset_notifier: ResetNotifier | None = None,
    ) -> None:
        self.engine = engine
        self.legacy_sessions = legacy_sessions
        self.trusted_origins = trusted_origins
        self.cookie_secure = cookie_secure
        self.reset_notifier = reset_notifier

    def set_reset_notifier(self, notifier: ResetNotifier | None) -> None:
        self.reset_notifier = notifier

    def close(self) -> None:
        self.engine.dispose()


def _locale(value: str) -> str:
    choices = []
    for entry in value.split(","):
        language, _, options = entry.strip().lower().partition(";")
        if language.split("-", 1)[0] not in {"ar", "en"}:
            continue
        try:
            quality = float(options.strip().removeprefix("q=")) if options else 1.0
        except ValueError:
            continue
        if 0 < quality <= 1:
            choices.append((quality, language[:2]))
    if choices and max(choices, key=lambda choice: choice[0])[1] == "ar":
        return "ar-EG"
    return "en-EG"


def _origin_key(request: Request) -> str:
    return (request.headers.get("origin") or (request.client.host if request.client else "loopback")).strip().lower()


def _set_session_cookie(response: Response, raw_token: str, *, secure: bool, audience: str) -> None:
    max_age = 12 * 3600 if audience == "patient" else 8 * 3600
    response.set_cookie(
        key=SESSION_COOKIE,
        value=raw_token,
        max_age=max_age,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/api/v1",
    )


def _clear_session_cookie(response: Response, *, secure: bool) -> None:
    response.delete_cookie(key=SESSION_COOKIE, path="/api/v1", httponly=True, secure=secure, samesite="lax")


def _no_store(response: Response, request_id: str) -> Response:
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Request-ID"] = request_id
    return response


def _check_transport_guards(request: Request, service: AccountLifecycleService, *, require_no_mixed: bool = True) -> str | None:
    if any(header in request.headers for header in OVERRIDE_HEADERS):
        raise IdentityError("validation_error")
    cookie_token = request.cookies.get(SESSION_COOKIE)
    auth_header = request.headers.get("authorization")
    if require_no_mixed and auth_header:
        # Cookie-based v1 account lifecycle isolates legacy bearer tokens and rejects mixed credentials.
        record_identity_deny(
            service.engine, request_id=request.state.request_id, action="login",
            resource_type="session", reason="unauthorized",
        )
        raise IdentityError("unauthorized")
    return cookie_token


def _error(request: Request, code: str, *, status: int | None = None, retry_after: int | None = None) -> JSONResponse:
    locale = _locale(request.headers.get("Accept-Language", ""))
    message = MESSAGES[code][locale == "ar-EG"]
    resp = error_response(request, status or IdentityError(code).status, code, message)
    if retry_after is not None:
        resp.headers["Retry-After"] = str(retry_after)
    return _no_store(resp, request.state.request_id)


def _service(request: Request) -> AccountLifecycleService:
    svc = getattr(request.app.state, "account_lifecycle", None)
    if svc is None:
        raise IdentityError("unavailable")
    return svc


def _parse_if_match(value: str | None) -> int:
    if not value:
        raise IdentityError("validation_error")
    cleaned = value.strip().removeprefix("W/").strip().strip('"')
    if not re.fullmatch(r"[1-9][0-9]{0,9}", cleaned):
        raise IdentityError("validation_error")
    return int(cleaned)


@router.post("/api/v1/auth/register", status_code=201)
def post_register(body: RegisterBody, request: Request):
    rid = request.state.request_id
    try:
        svc = _service(request)
        _check_transport_guards(request, svc)
        payload, raw_token = register_patient(
            svc.engine,
            display_name=body.display_name,
            email=body.email,
            password=body.password,
            phone=body.phone,
            locale=body.locale,
            birth_date=body.birth_date,
            accept_terms=body.accept_terms,
            policy_version=body.policy_version,
            device_label=body.device_label,
            request_id=rid,
            origin_key=_origin_key(request),
        )
        resp = JSONResponse(status_code=201, content=payload)
        _set_session_cookie(resp, raw_token, secure=svc.cookie_secure, audience="patient")
        return _no_store(resp, rid)
    except IdentityError as exc:
        return _error(request, exc.code, status=exc.status, retry_after=exc.retry_after)
    except (AuditUnavailableError, SQLAlchemyError):
        return _error(request, "unavailable", status=503)


@router.post("/api/v1/auth/login")
def post_login(body: LoginBody, request: Request):
    rid = request.state.request_id
    try:
        svc = _service(request)
        _check_transport_guards(request, svc)
        status_code, payload, raw_token = login_account(
            svc.engine,
            svc.legacy_sessions,
            email=body.email,
            password=body.password,
            audience=body.audience,
            device_label=body.device_label,
            request_id=rid,
            origin_key=_origin_key(request),
        )
        resp = JSONResponse(status_code=status_code, content=payload)
        if raw_token is not None:
            _set_session_cookie(resp, raw_token, secure=svc.cookie_secure, audience=payload["session"]["audience"])
        return _no_store(resp, rid)
    except IdentityError as exc:
        return _error(request, exc.code, status=exc.status, retry_after=exc.retry_after)
    except (AuditUnavailableError, SQLAlchemyError):
        return _error(request, "unavailable", status=503)


@router.post("/api/v1/auth/logout", status_code=204)
def post_logout(request: Request):
    rid = request.state.request_id
    try:
        svc = _service(request)
        cookie_token = _check_transport_guards(request, svc)
        logout_session(
            svc.engine,
            raw_token=cookie_token,
            csrf_header=request.headers.get("x-csrf-token"),
            origin_header=request.headers.get("origin"),
            trusted_origins=svc.trusted_origins,
            request_id=rid,
        )
        resp = Response(status_code=204)
        _clear_session_cookie(resp, secure=svc.cookie_secure)
        return _no_store(resp, rid)
    except IdentityError as exc:
        return _error(request, exc.code, status=exc.status, retry_after=exc.retry_after)
    except (AuditUnavailableError, SQLAlchemyError):
        return _error(request, "unavailable", status=503)


@router.post("/api/v1/auth/reset/request", status_code=202)
def post_reset_request(body: ResetRequestBody, request: Request):
    rid = request.state.request_id
    locale = _locale(request.headers.get("Accept-Language", ""))
    try:
        svc = _service(request)
        _check_transport_guards(request, svc)
        payload = request_password_reset(
            svc.engine,
            svc.reset_notifier,
            email=body.email,
            locale=locale,
            request_id=rid,
            origin_key=_origin_key(request),
        )
        return _no_store(JSONResponse(status_code=202, content=payload), rid)
    except IdentityError as exc:
        return _error(request, exc.code, status=exc.status, retry_after=exc.retry_after)
    except (AuditUnavailableError, SQLAlchemyError):
        return _error(request, "unavailable", status=503)


@router.post("/api/v1/auth/reset/confirm")
def post_reset_confirm(body: ResetConfirmBody, request: Request):
    rid = request.state.request_id
    try:
        svc = _service(request)
        _check_transport_guards(request, svc)
        payload = confirm_password_reset(
            svc.engine,
            raw_token=body.token,
            new_password=body.new_password,
            request_id=rid,
            origin_key=_origin_key(request),
        )
        resp = JSONResponse(status_code=200, content=payload)
        _clear_session_cookie(resp, secure=svc.cookie_secure)
        return _no_store(resp, rid)
    except IdentityError as exc:
        return _error(request, exc.code, status=exc.status, retry_after=exc.retry_after)
    except (AuditUnavailableError, SQLAlchemyError):
        return _error(request, "unavailable", status=503)


@router.get("/api/v1/me")
def get_me(request: Request):
    rid = request.state.request_id
    try:
        svc = _service(request)
        cookie_token = _check_transport_guards(request, svc)
        payload, etag = get_my_profile(svc.engine, raw_token=cookie_token, request_id=rid)
        resp = JSONResponse(status_code=200, content=payload)
        resp.headers["ETag"] = etag
        return _no_store(resp, rid)
    except IdentityError as exc:
        return _error(request, exc.code, status=exc.status, retry_after=exc.retry_after)
    except (AuditUnavailableError, SQLAlchemyError):
        return _error(request, "unavailable", status=503)


@router.patch("/api/v1/me")
def patch_me(body: ProfilePatchBody, request: Request):
    rid = request.state.request_id
    try:
        svc = _service(request)
        cookie_token = _check_transport_guards(request, svc)
        expected_version = _parse_if_match(request.headers.get("if-match"))
        fields_set = body.model_fields_set
        payload, etag = update_my_profile(
            svc.engine,
            raw_token=cookie_token,
            csrf_header=request.headers.get("x-csrf-token"),
            origin_header=request.headers.get("origin"),
            trusted_origins=svc.trusted_origins,
            expected_version=expected_version,
            display_name=body.display_name if "display_name" in fields_set else None,
            phone=body.phone if "phone" in fields_set else None,
            phone_set="phone" in fields_set,
            locale=body.locale if "locale" in fields_set else None,
            birth_date=body.birth_date if "birth_date" in fields_set else None,
            birth_date_set="birth_date" in fields_set,
            request_id=rid,
        )
        resp = JSONResponse(status_code=200, content=payload)
        resp.headers["ETag"] = etag
        return _no_store(resp, rid)
    except IdentityError as exc:
        return _error(request, exc.code, status=exc.status, retry_after=exc.retry_after)
    except (AuditUnavailableError, SQLAlchemyError):
        return _error(request, "unavailable", status=503)


@router.post("/api/v1/me/password")
def post_me_password(body: ChangePasswordBody, request: Request):
    rid = request.state.request_id
    try:
        svc = _service(request)
        cookie_token = _check_transport_guards(request, svc)
        payload, new_raw_token = change_my_password(
            svc.engine,
            raw_token=cookie_token,
            csrf_header=request.headers.get("x-csrf-token"),
            origin_header=request.headers.get("origin"),
            trusted_origins=svc.trusted_origins,
            current_password=body.current_password,
            new_password=body.new_password,
            request_id=rid,
        )
        resp = JSONResponse(status_code=200, content=payload)
        _set_session_cookie(resp, new_raw_token, secure=svc.cookie_secure, audience=payload["session"]["audience"])
        return _no_store(resp, rid)
    except IdentityError as exc:
        return _error(request, exc.code, status=exc.status, retry_after=exc.retry_after)
    except (AuditUnavailableError, SQLAlchemyError):
        return _error(request, "unavailable", status=503)


@router.get("/api/v1/me/sessions")
def get_me_sessions(request: Request):
    rid = request.state.request_id
    try:
        svc = _service(request)
        cookie_token = _check_transport_guards(request, svc)
        payload = list_my_sessions(svc.engine, raw_token=cookie_token, request_id=rid)
        return _no_store(JSONResponse(status_code=200, content=payload), rid)
    except IdentityError as exc:
        return _error(request, exc.code, status=exc.status, retry_after=exc.retry_after)
    except (AuditUnavailableError, SQLAlchemyError):
        return _error(request, "unavailable", status=503)


@router.delete("/api/v1/me/sessions/{session_id}", status_code=204)
def delete_me_session(session_id: UUID, request: Request):
    rid = request.state.request_id
    try:
        svc = _service(request)
        cookie_token = _check_transport_guards(request, svc)
        revoked_self = revoke_my_session(
            svc.engine,
            raw_token=cookie_token,
            csrf_header=request.headers.get("x-csrf-token"),
            origin_header=request.headers.get("origin"),
            trusted_origins=svc.trusted_origins,
            target_session_id=session_id,
            request_id=rid,
        )
        resp = Response(status_code=204)
        if revoked_self:
            _clear_session_cookie(resp, secure=svc.cookie_secure)
        return _no_store(resp, rid)
    except IdentityError as exc:
        return _error(request, exc.code, status=exc.status, retry_after=exc.retry_after)
    except (AuditUnavailableError, SQLAlchemyError):
        return _error(request, "unavailable", status=503)


@router.post("/api/v1/auth/mfa/enrol", status_code=201)
def post_mfa_enrol(body: MfaEnrolBody, request: Request):
    rid = request.state.request_id
    try:
        if body.kind != "totp":
            raise IdentityError("validation_error")
        svc = _service(request)
        cookie_token = _check_transport_guards(request, svc)
        payload = enrol_mfa(
            svc.engine,
            raw_token=cookie_token,
            csrf_header=request.headers.get("x-csrf-token"),
            origin_header=request.headers.get("origin"),
            trusted_origins=svc.trusted_origins,
            request_id=rid,
        )
        return _no_store(JSONResponse(status_code=201, content=payload), rid)
    except IdentityError as exc:
        return _error(request, exc.code, status=exc.status, retry_after=exc.retry_after)
    except (AuditUnavailableError, SQLAlchemyError):
        return _error(request, "unavailable", status=503)


@router.post("/api/v1/auth/mfa/verify")
def post_mfa_verify(body: MfaVerifyBody, request: Request):
    rid = request.state.request_id
    try:
        svc = _service(request)
        cookie_token = _check_transport_guards(request, svc)
        payload, new_raw_token = verify_mfa(
            svc.engine,
            raw_token=cookie_token,
            csrf_header=request.headers.get("x-csrf-token"),
            origin_header=request.headers.get("origin"),
            trusted_origins=svc.trusted_origins,
            challenge_token=body.challenge_token,
            factor_id=body.factor_id,
            code=body.code,
            expected_audience=body.audience,
            device_label=body.device_label,
            request_id=rid,
            origin_key=_origin_key(request),
        )
        resp = JSONResponse(status_code=200, content=payload)
        _set_session_cookie(resp, new_raw_token, secure=svc.cookie_secure, audience=payload["session"]["audience"])
        return _no_store(resp, rid)
    except IdentityError as exc:
        return _error(request, exc.code, status=exc.status, retry_after=exc.retry_after)
    except (AuditUnavailableError, SQLAlchemyError):
        return _error(request, "unavailable", status=503)


@router.post("/api/v1/auth/mfa/recover")
def post_mfa_recover(body: MfaRecoverBody, request: Request):
    rid = request.state.request_id
    try:
        svc = _service(request)
        cookie_token = _check_transport_guards(request, svc)
        payload, new_raw_token = recover_mfa(
            svc.engine,
            raw_token=cookie_token,
            csrf_header=request.headers.get("x-csrf-token"),
            origin_header=request.headers.get("origin"),
            trusted_origins=svc.trusted_origins,
            challenge_token=body.challenge_token,
            email=body.email,
            password=body.password,
            recovery_code=body.recovery_code,
            expected_audience=body.audience,
            device_label=body.device_label,
            request_id=rid,
            origin_key=_origin_key(request),
        )
        resp = JSONResponse(status_code=200, content=payload)
        _set_session_cookie(resp, new_raw_token, secure=svc.cookie_secure, audience=payload["session"]["audience"])
        return _no_store(resp, rid)
    except IdentityError as exc:
        return _error(request, exc.code, status=exc.status, retry_after=exc.retry_after)
    except (AuditUnavailableError, SQLAlchemyError):
        return _error(request, "unavailable", status=503)


@router.delete("/api/v1/me/factors/{factor_id}", status_code=204)
def delete_me_factor(factor_id: UUID, request: Request):
    rid = request.state.request_id
    try:
        svc = _service(request)
        cookie_token = _check_transport_guards(request, svc)
        remove_my_factor(
            svc.engine,
            raw_token=cookie_token,
            csrf_header=request.headers.get("x-csrf-token"),
            origin_header=request.headers.get("origin"),
            trusted_origins=svc.trusted_origins,
            factor_id=factor_id,
            request_id=rid,
        )
        return _no_store(Response(status_code=204), rid)
    except IdentityError as exc:
        return _error(request, exc.code, status=exc.status, retry_after=exc.retry_after)
    except (AuditUnavailableError, SQLAlchemyError):
        return _error(request, "unavailable", status=503)


@router.post("/api/v1/auth/elevated/verify")
def post_elevated_verify(request: Request):
    rid = request.state.request_id
    try:
        svc = _service(request)
        cookie_token = _check_transport_guards(request, svc)
        payload = verify_elevated_action(
            svc.engine,
            raw_token=cookie_token,
            csrf_header=request.headers.get("x-csrf-token"),
            origin_header=request.headers.get("origin"),
            trusted_origins=svc.trusted_origins,
            request_id=rid,
        )
        return _no_store(JSONResponse(status_code=200, content=payload), rid)
    except IdentityError as exc:
        return _error(request, exc.code, status=exc.status, retry_after=exc.retry_after)
    except (AuditUnavailableError, SQLAlchemyError):
        return _error(request, "unavailable", status=503)


def start_account_lifecycle(legacy_sessions, reset_notifier: ResetNotifier | None = None) -> AccountLifecycleService | None:
    """Open only a restricted non-owner connection to an explicitly configured disposable schema."""
    schema = os.getenv("ACCOUNT_DATABASE_SCHEMA", "")
    if not re.fullmatch(r"(workplace|identity)_[a-f0-9]{32}", schema):
        return None
    origins = frozenset(
        item.strip().rstrip("/")
        for item in os.getenv("ACCOUNT_TRUSTED_ORIGINS", "https://app.caredesk.example").split(",")
        if item.strip()
    )
    cookie_secure = os.getenv("ACCOUNT_COOKIE_SECURE", "true").strip().lower() != "false"
    engine = None
    try:
        url = make_url(os.getenv("ACCOUNT_DATABASE_URL", ""))
        if (
            url.drivername != "postgresql+psycopg"
            or url.database not in {"caredesk_001_test", "caredesk_003_test"}
            or url.host not in {"caredesk-003-pg", "caredesk-001-pg", "localhost", "127.0.0.1", "::1"}
            or url.query
        ):
            return None
        engine = create_engine(
            url, isolation_level="READ COMMITTED", hide_parameters=True, pool_pre_ping=True,
            pool_size=4, max_overflow=4,
            connect_args={
                "connect_timeout": 3,
                "options": f"-c search_path={schema},pg_catalog,pg_temp",
            },
        )
        with engine.connect() as db:
            restricted = db.scalar(text("""
                SELECT NOT (r.rolsuper OR r.rolbypassrls OR r.rolcreaterole OR r.rolcreatedb
                            OR r.rolreplication OR r.rolinherit)
                    AND current_setting('server_version_num')::int BETWEEN 160000 AND 169999
                    AND NOT pg_has_role(r.oid, n.nspowner, 'MEMBER')
                    AND NOT EXISTS (SELECT FROM pg_auth_members m WHERE m.member = r.oid)
                    AND has_schema_privilege(current_user, n.oid, 'USAGE')
                    AND NOT has_schema_privilege(current_user, n.oid, 'CREATE')
                    AND (SELECT count(*) FROM pg_class t WHERE t.relnamespace = n.oid
                         AND t.relname IN ('users','patients','sessions','auth_challenges',
                                           'auth_factors','identity_login_throttles','consents','audit_logs')
                         AND t.relrowsecurity AND t.relforcerowsecurity) = 8
                FROM pg_roles r JOIN pg_namespace n ON n.nspname = :schema
                WHERE r.rolname = current_user
            """), {"schema": schema})
        if restricted:
            return AccountLifecycleService(
                engine, legacy_sessions, trusted_origins=origins,
                cookie_secure=cookie_secure, reset_notifier=reset_notifier,
            )
    except (ArgumentError, SQLAlchemyError):
        pass
    if engine is not None:
        engine.dispose()
    return None


class IdentityAccessFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            path = args[2].partition("?")[0]
            if path.startswith("/api/v1/auth/") or path.startswith("/api/v1/me"):
                cleaned = re.sub(r"/[0-9a-fA-F-]{36}", "/{id}", path)
                record.args = (*args[:2], cleaned, *args[3:])
        return True


def redact_identity_access_logs() -> None:
    access_log = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, IdentityAccessFilter) for item in access_log.filters):
        access_log.addFilter(IdentityAccessFilter())
