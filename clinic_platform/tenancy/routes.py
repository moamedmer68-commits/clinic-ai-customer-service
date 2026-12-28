"""Default-off HTTP boundary for the synthetic workplace directory."""

import logging
import os
import re
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPBearer
from pydantic import BaseModel
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError, SQLAlchemyError

from clinic_platform.identity.sessions import SESSION_COOKIE
from clinic_platform.tenancy.service import ERRORS, DirectoryError, DirectoryService, ReadQuery
from support.api_common import bearer_token, error_response

router = APIRouter(dependencies=[Depends(HTTPBearer(auto_error=False, scheme_name="NamedStaffBearer"))])
logger = logging.getLogger(__name__)
WORKPLACES_PATH = "/api/v1/me/workplaces"
ROSTER_PATH = "/api/v1/clinics/{clinic_id}/branches/{branch_id}/roster"

MESSAGES = {
    "unauthorized": ("Authentication required", "يلزم تسجيل الدخول"),
    "not_found": ("Unavailable", "غير متاح"),
    "scope_changed": ("Restart from the first page", "ابدأ من الصفحة الأولى"),
    "validation_error": ("Invalid request", "طلب غير صالح"),
    "unavailable": ("Service unavailable", "الخدمة غير متاحة"),
}
OVERRIDE_HEADERS = frozenset({
    "x-api-key", "x-clinic-id", "x-branch-id", "x-role", "x-user-id",
    "x-actor-id", "x-membership-id", "x-staff-id", "x-permissions",
})


class Labels(BaseModel):
    ar: str
    en: str


class Workplace(BaseModel):
    clinic_id: UUID
    branch_id: UUID
    clinic_label: Labels
    branch_label: Labels
    role_codes: list[str]


class RosterEntry(BaseModel):
    public_staff_ref: UUID
    display_name: str
    role_labels: list[Labels]


class Page(BaseModel):
    next_cursor: str | None
    permission_revision: str


class WorkplacePage(Page):
    items: list[Workplace]


class RosterPage(Page):
    clinic_id: UUID
    branch_id: UUID
    branch_label: Labels
    items: list[RosterEntry]


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorBody(BaseModel):
    error: ErrorDetail
    request_id: str


RESPONSE_HEADERS = {
    "Cache-Control": {"schema": {"type": "string", "const": "no-store"}},
    "X-Request-ID": {"schema": {"type": "string"}},
}
ERROR_RESPONSES = {
    200: {"headers": RESPONSE_HEADERS},
    **{status: {"model": ErrorBody, "headers": RESPONSE_HEADERS} for status in ERRORS.values()},
}
PAGE_PARAMS = [
    {"name": "limit", "in": "query", "schema": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20}},
    {"name": "cursor", "in": "query", "schema": {"type": "string", "maxLength": 1024}},
    {"name": "Accept-Language", "in": "header", "schema": {"type": "string"}},
]
ROSTER_PARAMS = [
    {"name": name, "in": "path", "required": True, "schema": {"type": "string", "format": "uuid"}}
    for name in ("clinic_id", "branch_id")
]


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


def _parse(request: Request, clinic: str | None, branch: str | None) -> ReadQuery:
    if any(header in request.headers for header in OVERRIDE_HEADERS):
        raise DirectoryError("validation_error")
    pairs = request.query_params.multi_items()
    query = dict(pairs)
    if len(query) != len(pairs) or query.keys() - {"limit", "cursor"}:
        raise DirectoryError("validation_error")
    limit = query.get("limit", "20")
    if not re.fullmatch(r"[0-9]{1,2}", limit) or not 1 <= int(limit) <= 50:
        raise DirectoryError("validation_error")
    try:
        clinic_id = UUID(clinic) if clinic is not None else None
        branch_id = UUID(branch) if branch is not None else None
    except ValueError:
        raise DirectoryError("validation_error") from None
    return ReadQuery(clinic_id, branch_id, int(limit), query.get("cursor"))


def _read(request: Request, purpose: str, clinic: str | None = None, branch: str | None = None):
    locale = _locale(request.headers.get("Accept-Language", ""))
    request_id = request.state.request_id
    try:
        directory = request.app.state.workplace_directory
        if directory is None:
            logger.warning("Workplace directory service unavailable", extra={"request_id": request_id})
            raise DirectoryError("unavailable")
        staff_cookie = directory.staff_cookie_enabled and SESSION_COOKIE in request.cookies
        if staff_cookie:
            token = "" if "authorization" in request.headers else request.cookies[SESSION_COOKIE]
        else:
            token = bearer_token(request)
        return directory.read(token, purpose, locale, request_id,
                              lambda: _parse(request, clinic, branch), staff_cookie=staff_cookie)
    except DirectoryError as exc:
        message = MESSAGES[exc.code][locale == "ar-EG"]
        return error_response(request, exc.status, exc.code, message)


@router.get(WORKPLACES_PATH, response_model=WorkplacePage,
            responses={status: details for status, details in ERROR_RESPONSES.items() if status != 404},
            openapi_extra={"parameters": PAGE_PARAMS})
def get_workplaces(request: Request):
    return _read(request, "discovery")


@router.get(ROSTER_PATH, response_model=RosterPage, responses=ERROR_RESPONSES,
            openapi_extra={"parameters": PAGE_PARAMS + ROSTER_PARAMS})
def get_roster(request: Request):
    return _read(request, "roster", request.path_params["clinic_id"], request.path_params["branch_id"])


def start_directory(legacy_sessions, *, staff_cookie_enabled: bool = False) -> DirectoryService | None:
    """Open only a restricted connection to the explicitly configured disposable schema."""
    schema = os.getenv("WORKPLACE_DATABASE_SCHEMA", "")
    key = os.getenv("WORKPLACE_CURSOR_KEY", "").encode()
    if legacy_sessions is None or len(key) < 32:
        return None
    engine = None
    try:
        url = make_url(os.getenv("WORKPLACE_DATABASE_URL", ""))
        account_url = os.getenv("ACCOUNT_DATABASE_URL")
        shared_account_target = (
            staff_cookie_enabled
            and bool(account_url)
            and schema == os.getenv("ACCOUNT_DATABASE_SCHEMA", "")
            and url == make_url(account_url)
        )
        schema_pattern = (
            r"(?:workplace|identity)_[a-f0-9]{32}" if shared_account_target else r"workplace_[a-f0-9]{32}"
        )
        hosts = {"caredesk-001-pg", "localhost", "127.0.0.1", "::1"}
        databases = {"caredesk_001_test"}
        if shared_account_target:
            hosts.add("caredesk-003-pg")
            databases.add("caredesk_003_test")
        if (
            not re.fullmatch(schema_pattern, schema)
            or url.drivername != "postgresql+psycopg"
            or url.database not in databases
            or url.host not in hosts
            or url.query
        ):
            return None
        engine = create_engine(
            url, isolation_level="READ COMMITTED", hide_parameters=True, pool_pre_ping=True,
            pool_size=1, max_overflow=0,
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
                    AND (SELECT count(*) FROM pg_class table_info WHERE table_info.relnamespace = n.oid
                         AND table_info.relname IN ('clinics','branches','clinic_memberships',
                                                    'user_roles','roles','audit_logs')
                         AND table_info.relrowsecurity AND table_info.relforcerowsecurity) = 6
                FROM pg_roles r JOIN pg_namespace n ON n.nspname = :schema
                WHERE r.rolname = current_user
            """), {"schema": schema})
        if restricted:
            return DirectoryService(engine, legacy_sessions, key, staff_cookie_enabled=shared_account_target)
    except (ArgumentError, SQLAlchemyError):
        pass
    if engine is not None:
        engine.dispose()
    return None


class DirectoryAccessFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            path = args[2].partition("?")[0]
            if path == WORKPLACES_PATH or (path.startswith("/api/v1/clinics/") and "/roster" in path):
                record.args = (*args[:2], WORKPLACES_PATH if path == WORKPLACES_PATH else ROSTER_PATH, *args[3:])
        return True


def redact_directory_access_logs() -> None:
    access_log = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, DirectoryAccessFilter) for item in access_log.filters):
        access_log.addFilter(DirectoryAccessFilter())
