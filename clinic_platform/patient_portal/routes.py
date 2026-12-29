"""Versioned PAT-01 HTTP boundary for Feature 010 (default-off)."""

from __future__ import annotations

from datetime import date
import logging
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from clinic_platform.identity.routes import OVERRIDE_HEADERS, _locale, _parse_if_match
from clinic_platform.identity.sessions import SESSION_COOKIE, IdentityError
from clinic_platform.patient_portal.service import PatientPortalError


router = APIRouter(prefix="/api/v1")
_IDEMPOTENCY_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,128}$")

_MESSAGES = {
    "unauthorized": ("Authentication is required.", "يلزم تسجيل الدخول."),
    "forbidden": ("This action is only available to patient accounts.", "الإجراء ده متاح لحسابات المرضى بس."),
    "not_found": ("This record is unavailable.", "السجل ده غير متاح."),
    "conflict": ("This request can no longer be updated.", "مش ممكن تحديث الطلب ده دلوقتي."),
    "idempotency_mismatch": ("This request key was already used with different details.", "مفتاح الطلب ده اتستخدم قبل كده ببيانات مختلفة."),
    "stale_revision": ("This request changed elsewhere. Reload and try again.", "الطلب اتحدث في مكان تاني. أعد التحميل وحاول تاني."),
    "validation_error": ("Check your request details and try again.", "راجع بيانات الطلب وحاول تاني."),
    "unavailable": ("Patient service is temporarily unavailable. Try again shortly.", "خدمة المرضى غير متاحة مؤقتاً. حاول تاني بعد شوية."),
}


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateTicketBody(StrictBody):
    kind: Literal[
        "booking_issue",
        "reschedule_help",
        "cancellation_help",
        "account_help",
        "clinic_feedback",
        "handoff",
    ]
    summary: str = Field(min_length=1, max_length=1000)
    clinic_id: UUID | None = None
    branch_id: UUID | None = None
    appointment_id: UUID | None = None


class ReplyTicketBody(StrictBody):
    body: str = Field(min_length=1, max_length=2000)


class CloseTicketBody(StrictBody):
    reason: str | None = Field(default=None, max_length=200)


def _service(request: Request):
    if any(name in request.headers for name in OVERRIDE_HEADERS):
        raise PatientPortalError("validation_error")
    svc = getattr(request.app.state, "patient_portal", None)
    if svc is None:
        raise PatientPortalError("unavailable")
    return svc


def _idempotency_key(request: Request) -> str:
    key = request.headers.get("idempotency-key", "")
    if not _IDEMPOTENCY_PATTERN.fullmatch(key):
        raise PatientPortalError("validation_error")
    return key


def _if_match(request: Request) -> int:
    try:
        return _parse_if_match(request.headers.get("if-match"))
    except IdentityError as exc:
        raise PatientPortalError(exc.code) from None


def _json_response(request: Request, payload: dict, status_code: int = 200, *, etag: str | None = None) -> JSONResponse:
    locale = _locale(request.headers.get("accept-language", ""))
    response = JSONResponse(payload, status_code=status_code)
    response.headers.update({"Cache-Control": "no-store", "Content-Language": locale, "Vary": "Accept-Language"})
    if etag is not None:
        response.headers["ETag"] = etag
    return response


def _failure(request: Request, exc: PatientPortalError) -> JSONResponse:
    locale = _locale(request.headers.get("accept-language", ""))
    en_msg, ar_msg = _MESSAGES.get(exc.detail_code, _MESSAGES.get(exc.code, _MESSAGES["unavailable"]))
    body = {
        "error": {
            "code": exc.detail_code if exc.detail_code == "idempotency_mismatch" else exc.code,
            "message": ar_msg if locale == "ar-EG" else en_msg,
        },
        "request_id": request.state.request_id,
    }
    return _json_response(request, body, status_code=exc.status)


@router.get("/me/appointments")
def get_my_appointments(
    request: Request,
    bucket: Literal["upcoming", "past", "all"] = Query(default="upcoming"),
    clinic_id: UUID | None = Query(default=None),
    status: Literal[
        "held", "confirmed", "checked_in", "in_service",
        "completed", "cancelled", "expired", "no_show", "rescheduled",
    ] | None = Query(default=None),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    cursor: str | None = Query(default=None, max_length=512),
    limit: int = Query(default=20, ge=1, le=50),
):
    try:
        svc = _service(request)
        payload = svc.list_my_appointments(
            bucket=bucket,
            clinic_id=clinic_id,
            status=status,
            from_date=from_date,
            to_date=to_date,
            cursor=cursor,
            limit=limit,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=200)
    except PatientPortalError as exc:
        return _failure(request, exc)


@router.post("/tickets")
def post_ticket(request: Request, body: CreateTicketBody):
    try:
        svc = _service(request)
        locale = _locale(request.headers.get("accept-language", ""))
        result = svc.create_ticket(
            body.model_dump(mode="json"),
            locale=locale,
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        etag = f'"{int(result["ticket"]["version"])}"'
        return _json_response(request, result, status_code=int(result.get("status_code", 201)), etag=etag)
    except PatientPortalError as exc:
        return _failure(request, exc)


@router.get("/tickets")
def get_tickets(
    request: Request,
    status: Literal["pending", "acknowledged", "resolved", "cancelled"] | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=50),
):
    try:
        svc = _service(request)
        result = svc.list_tickets(
            status=status,
            limit=limit,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except PatientPortalError as exc:
        return _failure(request, exc)


@router.get("/tickets/{ticket_id}")
def get_ticket(request: Request, ticket_id: UUID):
    try:
        svc = _service(request)
        payload, etag = svc.get_ticket(
            ticket_id,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=200, etag=etag)
    except PatientPortalError as exc:
        return _failure(request, exc)


@router.post("/tickets/{ticket_id}/replies")
def post_ticket_reply(request: Request, ticket_id: UUID, body: ReplyTicketBody):
    try:
        svc = _service(request)
        result, etag = svc.reply_ticket(
            ticket_id,
            body_text=body.body,
            revision=_if_match(request),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=int(result.get("status_code", 201)), etag=etag)
    except PatientPortalError as exc:
        return _failure(request, exc)


@router.post("/tickets/{ticket_id}/close")
def post_ticket_close(request: Request, ticket_id: UUID, body: CloseTicketBody | None = None):
    try:
        svc = _service(request)
        locale = _locale(request.headers.get("accept-language", ""))
        result, etag = svc.close_ticket(
            ticket_id,
            locale=locale,
            revision=_if_match(request),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=int(result.get("status_code", 200)), etag=etag)
    except PatientPortalError as exc:
        return _failure(request, exc)


class PatientPortalAccessFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            path = args[2].partition("?")[0]
            if re.fullmatch(r"/api/v1/tickets/[^/]+(?:/(replies|close))?", path):
                tail = ""
                if path.endswith("/replies"):
                    tail = "/replies"
                elif path.endswith("/close"):
                    tail = "/close"
                record.args = (*args[:2], f"/api/v1/tickets/{{id}}{tail}", *args[3:])
            elif path == "/api/v1/me/appointments":
                record.args = (*args[:2], "/api/v1/me/appointments", *args[3:])
        return True


def redact_patient_portal_access_logs() -> None:
    access_log = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, PatientPortalAccessFilter) for item in access_log.filters):
        access_log.addFilter(PatientPortalAccessFilter())
