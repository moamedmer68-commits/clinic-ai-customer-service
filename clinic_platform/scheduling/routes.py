"""Versioned SCH resources for the default-off local inventory slice."""

from datetime import date, time
import logging
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, NaiveDatetime, field_validator

from clinic_platform.identity.routes import OVERRIDE_HEADERS, _error, _locale, _parse_if_match
from clinic_platform.identity.sessions import IdentityError, SESSION_COOKIE
from clinic_platform.scheduling.rules import CivilTimeError
from support.api_common import error_response


router = APIRouter(prefix="/api/v1")
BRANCH = "/clinics/{clinic_id}/branches/{branch_id}"


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class WeeklyRule(Input):
    weekday: int = Field(ge=1, le=7)
    opens: time
    closes: time
    valid_from: date
    valid_until: date | None = None

    @field_validator("opens", "closes")
    @classmethod
    def local_time(cls, value: time) -> time:
        if value.tzinfo is not None:
            raise ValueError("Enter a local time without an offset")
        return value


class Hours(Input):
    assignment_id: UUID
    zone: Literal["Africa/Cairo"]
    rules: list[WeeklyRule] = Field(max_length=32)


class ExceptionIntent(Input):
    assignment_id: UUID | None = None
    kind: Literal["emergency", "closure", "extra_hours"]
    starts_local: NaiveDatetime
    ends_local: NaiveDatetime
    starts_offset: str | None = Field(None, pattern=r"^[+-][0-9]{2}:[0-9]{2}$")
    ends_offset: str | None = Field(None, pattern=r"^[+-][0-9]{2}:[0-9]{2}$")
    reason_code: str = Field(pattern=r"^[a-z][a-z0-9_]{1,63}$")


class ExceptionCommand(ExceptionIntent):
    preview_id: UUID


class Reopen(Input):
    assignment_id: UUID | None = None


def _failure(request: Request, exc: IdentityError | CivilTimeError):
    ar = _locale(request.headers.get("accept-language", "")) == "ar-EG"
    if isinstance(exc, CivilTimeError):
        reason = str(exc)
        messages = {
            "nonexistent_time": ("This local time does not exist. Choose another time.", "الوقت المحلي ده مش موجود. اختار وقت تاني."),
            "ambiguous_time": ("Choose the UTC offset for this repeated local time.", "اختار فرق التوقيت للساعة المحلية المتكررة."),
            "invalid_offset": ("Choose an offset valid for this local time.", "اختار فرق توقيت صالح للوقت المحلي ده."),
            "overlapping_hours": ("Working periods overlap. Change the highlighted schedule.", "فترات العمل متداخلة. عدّل المواعيد."),
            "invalid_hours": ("Set a valid time range and effective dates.", "حدّد فترة وقت وتواريخ سريان صالحة."),
        }
        message = messages.get(reason, ("Check the local time and date range.", "راجع الوقت المحلي والفترة."))
        return JSONResponse({"error": {"code": reason, "message": message[ar], "offsets": exc.offsets, "field": exc.field},
                             "request_id": request.state.request_id}, status_code=422)
    if exc.code in {"conflict", "stale_revision", "expired"}:
        messages = {
            "conflict": ("The schedule or affected visits changed. Review and try again.", "الجدول أو الزيارات المتأثرة اتغيّرت. راجع وحاول تاني."),
            "stale_revision": ("The schedule changed. Reload before trying again.", "الجدول اتغيّر. حمّل الصفحة من جديد قبل المحاولة."),
            "expired": ("The preview expired. Review the current impact.", "المعاينة انتهت. راجع التأثير الحالي."),
        }
        return error_response(request, exc.status, exc.code, messages[exc.code][ar])
    return _error(request, exc.code, retry_after=exc.retry_after)


def _run(request: Request, action: str, clinic: UUID, branch: UUID, body: dict | None = None):
    try:
        if any(name in request.headers for name in OVERRIDE_HEADERS):
            raise IdentityError("validation_error")
        service = request.app.state.doctor_inventory
        if service is None:
            raise IdentityError("unavailable")
        payload = dict(body or {})
        if action in {"hours_write", "close", "reopen"}:
            key = request.headers.get("idempotency-key", "")
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", key):
                raise IdentityError("validation_error")
            payload.update(idempotency_key=key, revision=_parse_if_match(request.headers.get("if-match")))
        return service.execute(action, clinic, branch, payload, raw_token=request.cookies.get(SESSION_COOKIE),
                               csrf=request.headers.get("x-csrf-token"), origin=request.headers.get("origin"),
                               request_id=request.state.request_id)
    except (CivilTimeError, IdentityError) as exc:
        return _failure(request, exc)


@router.get(BRANCH + "/hours")
def get_hours(request: Request, clinic_id: UUID, branch_id: UUID):
    return _run(request, "hours_read", clinic_id, branch_id)


@router.put(BRANCH + "/hours")
def put_hours(request: Request, clinic_id: UUID, branch_id: UUID, body: Hours):
    return _run(request, "hours_write", clinic_id, branch_id, body.model_dump(mode="json"))


@router.post(BRANCH + "/exceptions/preview")
def preview(request: Request, clinic_id: UUID, branch_id: UUID, body: ExceptionIntent):
    return _run(request, "preview", clinic_id, branch_id, body.model_dump(mode="json"))


@router.post(BRANCH + "/exceptions")
def publish_exception(request: Request, clinic_id: UUID, branch_id: UUID, body: ExceptionCommand):
    return _run(request, "close", clinic_id, branch_id, body.model_dump(mode="json"))


@router.get(BRANCH + "/exceptions")
def get_exceptions(request: Request, clinic_id: UUID, branch_id: UUID):
    return _run(request, "exceptions_read", clinic_id, branch_id)


@router.get(BRANCH + "/exceptions/{exception_id}")
def get_exception(request: Request, clinic_id: UUID, branch_id: UUID, exception_id: UUID):
    result = _run(request, "exceptions_read", clinic_id, branch_id)
    if isinstance(result, dict):
        found = next((item for item in result["items"] if item["id"] == str(exception_id)), None)
        return found if found is not None else _failure(request, IdentityError("not_found"))
    return result


@router.post(BRANCH + "/exceptions/{exception_id}/reopen")
def reopen(request: Request, clinic_id: UUID, branch_id: UUID, exception_id: UUID, body: Reopen):
    return _run(request, "reopen", clinic_id, branch_id,
                {**body.model_dump(mode="json"), "exception_id": str(exception_id)})


@router.get(BRANCH + "/slots")
def get_slots(request: Request, clinic_id: UUID, branch_id: UUID, service_id: UUID,
              start_date: date, end_date: date):
    try:
        if any(name in request.headers for name in OVERRIDE_HEADERS):
            raise IdentityError("validation_error")
        service = request.app.state.doctor_inventory
        if service is None:
            raise IdentityError("unavailable")
        return service.public_slots(clinic_id, branch_id, service_id, start_date, end_date)
    except IdentityError as exc:
        return _failure(request, exc)


class ScheduleAccessFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            path = args[2].partition("?")[0]
            match = re.fullmatch(r"/api/v1/clinics/[^/]+/branches/[^/]+/(hours|slots|exceptions)(/.*)?", path)
            if match:
                tail = match[2] or ""
                if tail != "/preview":
                    tail = re.sub(r"^/[^/]+", "/{id}", tail)
                record.args = (*args[:2], "/api/v1/clinics/{id}/branches/{id}/" + match[1] + tail, *args[3:])
        return True


def redact_schedule_access_logs() -> None:
    access_log = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, ScheduleAccessFilter) for item in access_log.filters):
        access_log.addFilter(ScheduleAccessFilter())
