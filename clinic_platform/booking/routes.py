"""Versioned APT-02 HTTP boundary for Feature 009 (default-off)."""

from __future__ import annotations

from datetime import date, datetime
import logging
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from clinic_platform.booking.service import BookingError
from clinic_platform.identity.routes import OVERRIDE_HEADERS, _locale, _parse_if_match
from clinic_platform.identity.sessions import SESSION_COOKIE, IdentityError
from support.api_common import error_response


router = APIRouter(prefix="/api/v1")
BRANCH = "/clinics/{clinic_id}/branches/{branch_id}"
_IDEMPOTENCY_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,128}$")

_MESSAGES = {
    "unauthorized": ("Authentication is required.", "يلزم تسجيل الدخول."),
    "forbidden": ("You do not have permission for this action.", "مش مسموح لك تنفذ الإجراء ده."),
    "not_found": ("This visit or slot is unavailable.", "الزيارة أو الموعد ده غير متاح."),
    "conflict": ("This time is no longer available. Choose another time.", "الموعد ده مبقتش متاح. اختار وقت تاني."),
    "terms_changed": ("Visit terms or price changed. Review the updated terms and confirm again.", "شروط أو سعر الزيارة اتغيروا. راجع الشروط الجديدة وأكّد تاني."),
    "idempotency_mismatch": ("This request key was already used with different details.", "مفتاح الطلب ده اتستخدم قبل كده ببيانات مختلفة."),
    "expired": ("This hold expired. Review the current time and price before booking.", "انتهت مدة الحجز المؤقت. راجع الوقت والسعر الحاليين قبل التأكيد."),
    "stale_revision": ("This visit changed elsewhere. Reload and try again.", "الزيارة اتحدثت في مكان تاني. حمّل الصفحة من جديد وحاول تاني."),
    "validation_error": ("Check the visit details and try again.", "راجع بيانات الزيارة وحاول تاني."),
    "unavailable": ("Booking service is temporarily unavailable. Try again shortly.", "خدمة الحجز غير متاحة مؤقتاً. حاول تاني بعد شوية."),
}


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterClinicPatientBody(StrictBody):
    display_name: str = Field(min_length=1, max_length=160)
    phone: str | None = Field(default=None, min_length=4, max_length=32)
    birth_date: date | None = None
    local_ref: str | None = Field(default=None, min_length=1, max_length=64)


class TermsExpectation(StrictBody):
    doctor_id: UUID
    service_id: UUID
    expected_slot_version: int = Field(ge=1)
    expected_starts_at: datetime
    expected_pricing_id: UUID
    expected_price_version: int = Field(ge=1)
    expected_amount_minor: int = Field(ge=0)
    expected_currency: str = Field(min_length=3, max_length=3)
    expected_policy_version: int = Field(ge=1)
    agreed_to_terms: bool = True

    @field_validator("expected_starts_at")
    @classmethod
    def require_tz(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("Timezone offset is required")
        return value

    @field_validator("agreed_to_terms")
    @classmethod
    def require_agreement(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("Explicit agreement to visit terms is required")
        return value


class BookOrHoldBody(TermsExpectation):
    slot_id: UUID
    source: Literal["online", "phone", "walk_in", "assisted"] = "online"
    clinic_patient_id: UUID | None = None


class ConfirmHoldBody(TermsExpectation):
    pass


class RescheduleBody(TermsExpectation):
    target_slot_id: UUID
    reason_code: str = Field(default="visit_rescheduled", pattern=r"^[a-z][a-z0-9_]{1,63}$")


class CancelBody(StrictBody):
    reason_code: str = Field(pattern=r"^[a-z][a-z0-9_]{1,63}$")
    expected_policy_version: int = Field(ge=1)


class OperationLookupBody(StrictBody):
    clinic_id: UUID
    branch_id: UUID
    operation: Literal[
        "booking_create",
        "booking_hold",
        "booking_confirm",
        "booking_cancel",
        "booking_reschedule",
        "booking_patient_register",
    ]
    idempotency_key: str = Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")


def _failure(request: Request, exc: BookingError) -> JSONResponse:
    locale = _locale(request.headers.get("accept-language", ""))
    ar = locale == "ar-EG"
    en_msg, ar_msg = _MESSAGES.get(exc.detail_code, _MESSAGES.get(exc.code, _MESSAGES["unavailable"]))
    body: dict = {
        "error": {
            "code": exc.detail_code if exc.detail_code in ("terms_changed", "idempotency_mismatch") else exc.code,
            "message": ar_msg if ar else en_msg,
        },
        "request_id": request.state.request_id,
    }
    if exc.current_terms is not None:
        body["current_terms"] = exc.current_terms
    response = JSONResponse(body, status_code=exc.status)
    response.headers.update({"Cache-Control": "no-store", "Content-Language": locale, "Vary": "Accept-Language"})
    return response


def _service(request: Request):
    if any(name in request.headers for name in OVERRIDE_HEADERS):
        raise BookingError("validation_error")
    svc = getattr(request.app.state, "booking_authority", None)
    if svc is None:
        raise BookingError("unavailable")
    return svc


def _idempotency_key(request: Request) -> str:
    key = request.headers.get("idempotency-key", "")
    if not _IDEMPOTENCY_PATTERN.fullmatch(key):
        raise BookingError("validation_error")
    return key


def _if_match(request: Request) -> int:
    try:
        return _parse_if_match(request.headers.get("if-match"))
    except IdentityError as exc:
        raise BookingError(exc.code) from None


def _json_response(request: Request, payload: dict, status_code: int = 200) -> JSONResponse:
    locale = _locale(request.headers.get("accept-language", ""))
    response = JSONResponse(payload, status_code=status_code)
    response.headers.update({"Cache-Control": "no-store", "Content-Language": locale, "Vary": "Accept-Language"})
    return response


@router.post(BRANCH + "/patients")
def register_clinic_patient(request: Request, clinic_id: UUID, branch_id: UUID, body: RegisterClinicPatientBody):
    try:
        svc = _service(request)
        result = svc.register_clinic_patient(
            clinic_id,
            branch_id,
            body.model_dump(mode="json"),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=int(result.get("status_code", 201)))
    except BookingError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/appointments")
def create_appointment(request: Request, clinic_id: UUID, branch_id: UUID, body: BookOrHoldBody):
    try:
        svc = _service(request)
        result = svc.create_or_hold(
            clinic_id,
            branch_id,
            "confirm",
            body.model_dump(mode="json"),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=int(result.get("status_code", 201)))
    except BookingError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/holds")
def create_hold(request: Request, clinic_id: UUID, branch_id: UUID, body: BookOrHoldBody):
    try:
        svc = _service(request)
        result = svc.create_or_hold(
            clinic_id,
            branch_id,
            "hold",
            body.model_dump(mode="json"),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=int(result.get("status_code", 201)))
    except BookingError as exc:
        return _failure(request, exc)


@router.get(BRANCH + "/appointments/{appointment_id}")
def get_appointment(request: Request, clinic_id: UUID, branch_id: UUID, appointment_id: UUID):
    try:
        svc = _service(request)
        result = svc.read_appointment(
            clinic_id,
            branch_id,
            appointment_id,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except BookingError as exc:
        return _failure(request, exc)


@router.get("/visits/{appointment_id}")
def get_patient_visit(request: Request, appointment_id: UUID):
    try:
        svc = _service(request)
        result = svc.read_patient_visit(
            appointment_id,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except BookingError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/appointments/{appointment_id}/confirm")
def confirm_hold(request: Request, clinic_id: UUID, branch_id: UUID, appointment_id: UUID, body: ConfirmHoldBody):
    try:
        svc = _service(request)
        result = svc.confirm_hold(
            clinic_id,
            branch_id,
            appointment_id,
            body.model_dump(mode="json"),
            revision=_if_match(request),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except BookingError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/appointments/{appointment_id}/reschedule")
def reschedule_appointment(request: Request, clinic_id: UUID, branch_id: UUID, appointment_id: UUID, body: RescheduleBody):
    try:
        svc = _service(request)
        result = svc.reschedule(
            clinic_id,
            branch_id,
            appointment_id,
            body.model_dump(mode="json"),
            revision=_if_match(request),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except BookingError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/appointments/{appointment_id}/cancel")
def cancel_appointment_route(request: Request, clinic_id: UUID, branch_id: UUID, appointment_id: UUID, body: CancelBody):
    try:
        svc = _service(request)
        result = svc.cancel(
            clinic_id,
            branch_id,
            appointment_id,
            body.model_dump(mode="json"),
            revision=_if_match(request),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except BookingError as exc:
        return _failure(request, exc)


@router.post("/operations/lookup")
def lookup_operation(request: Request, body: OperationLookupBody):
    try:
        svc = _service(request)
        result = svc.lookup_operation(
            body.clinic_id,
            body.branch_id,
            body.operation,
            body.idempotency_key,
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except BookingError as exc:
        return _failure(request, exc)


class BookingAccessFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            path = args[2].partition("?")[0]
            match = re.fullmatch(
                r"/api/v1/clinics/[^/]+/branches/[^/]+/(appointments|holds|patients)(?:/[^/]+(/(confirm|cancel|reschedule))?)?",
                path,
            )
            if match:
                kind = match.group(1)
                action = match.group(2) or ""
                has_id = path.count("/") >= 8
                tail = ("/{id}" + action) if has_id else ""
                record.args = (*args[:2], f"/api/v1/clinics/{{id}}/branches/{{id}}/{kind}{tail}", *args[3:])
            elif re.fullmatch(r"/api/v1/visits/[^/]+", path):
                record.args = (*args[:2], "/api/v1/visits/{id}", *args[3:])
        return True


def redact_booking_access_logs() -> None:
    access_log = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, BookingAccessFilter) for item in access_log.filters):
        access_log.addFilter(BookingAccessFilter())
