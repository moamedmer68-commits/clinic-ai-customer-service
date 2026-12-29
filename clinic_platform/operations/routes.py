"""Versioned APT / Q / FIN HTTP boundary for Feature 012 (OPS-01, default-off)."""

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
from clinic_platform.operations.service import ClinicShiftError


router = APIRouter(prefix="/api/v1")
BRANCH = "/clinics/{clinic_id}/branches/{branch_id}"
_IDEMPOTENCY_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,128}$")

_MESSAGES: dict[str, tuple[str, str]] = {
    "unauthorized": ("Authentication is required.", "يلزم تسجيل الدخول."),
    "forbidden": ("You do not have permission for this shift operation.", "مش مسموح لك تنفذ العملية دي في الشيفت."),
    "mfa_required": ("Fresh two-step verification is required to approve a cash variance.", "يلزم تحقق ثنائي حديث لاعتماد فرق الدرج."),
    "self_approval_forbidden": ("A variance must be approved by a different authorized reviewer.", "اعتماد فرق الدرج لازم يكون من مراجع مختلف ومصرّح له."),
    "not_found": ("This clinic shift record is unavailable.", "سجل الشيفت ده غير متاح."),
    "conflict": ("This shift action conflicts with the current record state.", "الإجراء ده بيتعارض مع الحالة الحالية للسجل."),
    "idempotency_mismatch": ("This request key was already used with different details.", "مفتاح الطلب ده اتستخدم قبل كده ببيانات مختلفة."),
    "grace_period_active": ("No-show is available only after the 15-minute grace period.", "تسجيل الغياب متاح فقط بعد مرور فترة السماح 15 دقيقة."),
    "no_show_blocked_after_checkin": ("Cannot mark a checked-in, in-service, or completed patient absent.", "مينفعش تسجل مريض حاضر أو جوه الكشف أو أنهى الكشف كغائب."),
    "queue_already_called": ("Another queue ticket is already called for this doctor.", "في رقم تاني منادى عليه حالياً لنفس الدكتور."),
    "drawer_closed": ("This branch cash drawer is already closed for the day.", "درج الكاش للفرع ده مقفول بالفعل لليوم ده."),
    "over_refund": ("Refund exceeds the remaining refundable cash balance.", "قيمة الاسترداد أكبر من الرصيد المتبقي القابل للاسترداد."),
    "variance_reason_required": ("A cash variance requires a written explanation before submission.", "فرق الدرج بيتطلب كتابة سبب واضح قبل التقديم."),
    "stale_revision": ("This record changed elsewhere. Reload and try again.", "السجل اتغير في مكان تاني. حدّث الصفحة وحاول تاني."),
    "validation_error": ("Check the submitted shift details and try again.", "راجع بيانات الشيفت المدخلة وحاول تاني."),
    "unavailable": ("Clinic shift service is temporarily unavailable. Try again shortly.", "خدمة تشغيل الشيفت غير متاحة مؤقتاً. حاول تاني بعد شوية."),
}


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TransitionBody(StrictBody):
    target_status: Literal["checked_in", "in_service", "completed", "no_show", "cancelled"]
    reason_code: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9_]{1,63}$")
    reason_note: str | None = Field(default=None, max_length=300)


class QueueCallBody(StrictBody):
    action: Literal["call", "delay", "left"]
    delay_minutes: int | None = Field(default=None, ge=1, le=240)


class CreateInvoiceBody(StrictBody):
    appointment_id: UUID
    amount_minor: int | None = Field(default=None, ge=0)
    currency: str = Field(default="EGP", min_length=3, max_length=3)


class CollectCashBody(StrictBody):
    invoice_id: UUID
    amount_minor: int = Field(ge=1)
    currency: str = Field(default="EGP", min_length=3, max_length=3)
    collector_reference: str = Field(min_length=2, max_length=80)


class RefundCashBody(StrictBody):
    amount_minor: int = Field(ge=1)
    reason: str = Field(min_length=3, max_length=300)


class RecordExpenseBody(StrictBody):
    local_day: date | None = None
    amount_minor: int = Field(ge=1)
    currency: str = Field(default="EGP", min_length=3, max_length=3)
    category: str = Field(min_length=2, max_length=64)
    reason: str = Field(min_length=3, max_length=300)


class SubmitCloseBody(StrictBody):
    local_day: date | None = None
    currency: str = Field(default="EGP", min_length=3, max_length=3)
    actual_minor: int = Field(ge=0)
    reason: str | None = Field(default=None, max_length=500)


class ApproveCloseBody(StrictBody):
    approval_reason: str = Field(min_length=3, max_length=500)


def _failure(request: Request, exc: ClinicShiftError) -> JSONResponse:
    locale = _locale(request.headers.get("accept-language", ""))
    ar = locale == "ar-EG"
    en_msg, ar_msg = _MESSAGES.get(exc.detail_code, _MESSAGES.get(exc.code, _MESSAGES["unavailable"]))
    body = {
        "error": {
            "code": exc.detail_code,
            "message": ar_msg if ar else en_msg,
        },
        "request_id": request.state.request_id,
    }
    response = JSONResponse(body, status_code=exc.status)
    response.headers.update({"Cache-Control": "no-store", "Content-Language": locale, "Vary": "Accept-Language"})
    return response


def _service(request: Request):
    if any(name in request.headers for name in OVERRIDE_HEADERS):
        raise ClinicShiftError("validation_error")
    svc = getattr(request.app.state, "clinic_shift", None)
    if svc is None:
        raise ClinicShiftError("unavailable")
    return svc


def _idempotency_key(request: Request) -> str:
    key = request.headers.get("idempotency-key", "")
    if not _IDEMPOTENCY_PATTERN.fullmatch(key):
        raise ClinicShiftError("validation_error")
    return key


def _if_match(request: Request) -> int:
    try:
        return _parse_if_match(request.headers.get("if-match"))
    except IdentityError as exc:
        raise ClinicShiftError(exc.code) from None


def _json_response(request: Request, payload: dict, status_code: int = 200, etag: int | None = None) -> JSONResponse:
    locale = _locale(request.headers.get("accept-language", ""))
    response = JSONResponse(payload, status_code=status_code)
    response.headers.update({"Cache-Control": "no-store", "Content-Language": locale, "Vary": "Accept-Language"})
    if etag is not None:
        response.headers["ETag"] = f'"{etag}"'
    return response


@router.get(BRANCH + "/appointments")
def list_shift_appointments(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    day: date | None = Query(default=None),
    doctor_id: UUID | None = Query(default=None),
    appointment_id: UUID | None = Query(default=None),
    status: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=80),
    limit: int = Query(default=50, ge=1, le=100),
):
    try:
        svc = _service(request)
        result = svc.list_appointments(
            clinic_id,
            branch_id,
            day=day,
            doctor_id=doctor_id,
            appointment_id=appointment_id,
            status=status,
            q=q,
            limit=limit,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except ClinicShiftError as exc:
        return _failure(request, exc)


@router.get(BRANCH + "/patients")
def search_branch_patients(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    q: str | None = Query(default=None, max_length=80),
    phone: str | None = Query(default=None, max_length=32),
    limit: int = Query(default=25, ge=1, le=50),
):
    try:
        svc = _service(request)
        result = svc.search_patients(
            clinic_id,
            branch_id,
            q=q,
            phone=phone,
            limit=limit,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except ClinicShiftError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/appointments/{appointment_id}/transition")
def transition_shift_appointment(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    appointment_id: UUID,
    body: TransitionBody,
):
    try:
        svc = _service(request)
        result = svc.transition_appointment(
            clinic_id,
            branch_id,
            appointment_id,
            body.model_dump(mode="json"),
            expected_version=_if_match(request),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        appt = result.get("appointment") or {}
        return _json_response(request, result, status_code=int(result.get("status_code", 200)), etag=appt.get("version"))
    except ClinicShiftError as exc:
        return _failure(request, exc)


@router.get(BRANCH + "/queue")
def list_branch_queue(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    day: date | None = Query(default=None),
    doctor_id: UUID | None = Query(default=None),
    view: Literal["staff", "public"] = Query(default="staff"),
):
    try:
        svc = _service(request)
        result = svc.list_queue(
            clinic_id,
            branch_id,
            day=day,
            doctor_id=doctor_id,
            view=view,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except ClinicShiftError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/queue/{entry_id}/call")
def call_branch_queue(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    entry_id: UUID,
    body: QueueCallBody,
):
    try:
        svc = _service(request)
        result = svc.call_queue_entry(
            clinic_id,
            branch_id,
            entry_id,
            body.model_dump(mode="json"),
            expected_version=_if_match(request),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        entry = result.get("entry") or {}
        return _json_response(request, result, status_code=int(result.get("status_code", 200)), etag=entry.get("version"))
    except ClinicShiftError as exc:
        return _failure(request, exc)


@router.get(BRANCH + "/invoices")
def list_branch_invoices(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    day: date | None = Query(default=None),
    appointment_id: UUID | None = Query(default=None),
):
    try:
        svc = _service(request)
        result = svc.list_invoices(
            clinic_id,
            branch_id,
            day=day,
            appointment_id=appointment_id,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except ClinicShiftError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/invoices")
def create_branch_invoice(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    body: CreateInvoiceBody,
):
    try:
        svc = _service(request)
        result = svc.create_invoice(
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
    except ClinicShiftError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/cash")
def collect_branch_cash(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    body: CollectCashBody,
):
    try:
        svc = _service(request)
        result = svc.collect_cash(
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
    except ClinicShiftError as exc:
        return _failure(request, exc)


@router.get(BRANCH + "/receipts/{payment_id}")
def get_branch_receipt(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    payment_id: UUID,
):
    try:
        svc = _service(request)
        result = svc.get_receipt(
            clinic_id,
            branch_id,
            payment_id,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except ClinicShiftError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/payments/{payment_id}/refund")
def refund_branch_cash(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    payment_id: UUID,
    body: RefundCashBody,
):
    try:
        svc = _service(request)
        result = svc.refund_cash(
            clinic_id,
            branch_id,
            payment_id,
            body.model_dump(mode="json"),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=int(result.get("status_code", 201)))
    except ClinicShiftError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/expenses")
def record_branch_expense(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    body: RecordExpenseBody,
):
    try:
        svc = _service(request)
        result = svc.record_expense(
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
    except ClinicShiftError as exc:
        return _failure(request, exc)


@router.get(BRANCH + "/close")
def get_branch_close(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    day: date | None = Query(default=None),
    currency: str = Query(default="EGP", min_length=3, max_length=3),
):
    try:
        svc = _service(request)
        result = svc.get_close(
            clinic_id,
            branch_id,
            day=day,
            currency=currency,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        rec = result.get("reconciliation") or {}
        return _json_response(request, result, status_code=200, etag=rec.get("version"))
    except ClinicShiftError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/close")
def submit_branch_close(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    body: SubmitCloseBody,
):
    try:
        svc = _service(request)
        result = svc.submit_close(
            clinic_id,
            branch_id,
            body.model_dump(mode="json"),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        rec = result.get("reconciliation") or {}
        return _json_response(request, result, status_code=int(result.get("status_code", 201)), etag=rec.get("version"))
    except ClinicShiftError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/close/{reconciliation_id}/approve")
def approve_branch_close(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    reconciliation_id: UUID,
    body: ApproveCloseBody,
):
    try:
        svc = _service(request)
        result = svc.approve_close(
            clinic_id,
            branch_id,
            reconciliation_id,
            body.model_dump(mode="json"),
            expected_version=_if_match(request),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        rec = result.get("reconciliation") or {}
        return _json_response(request, result, status_code=int(result.get("status_code", 200)), etag=rec.get("version"))
    except ClinicShiftError as exc:
        return _failure(request, exc)


class ClinicShiftAccessFilter(logging.Filter):
    """Strip clinic/branch/patient/appointment/receipt/reconciliation IDs & query strings from access logs."""

    _PATTERN = re.compile(
        r"/api/v1/clinics/[^/]+/branches/[^/]+/"
        r"(appointments|patients|queue|invoices|cash|receipts|payments|expenses|close)"
        r"(?:/[^/]+(/(transition|call|refund|approve))?)?"
    )

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            raw = args[2]
            path = raw.partition("?")[0]
            match = self._PATTERN.fullmatch(path)
            if match:
                kind = match.group(1)
                action = match.group(2) or ""
                has_id = path.count("/") >= 8
                tail = ("/{id}" + action) if has_id else ""
                record.args = (*args[:2], f"/api/v1/clinics/{{id}}/branches/{{id}}/{kind}{tail}", *args[3:])
        return True


def redact_clinic_shift_access_logs() -> None:
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, ClinicShiftAccessFilter) for f in access.filters):
        access.addFilter(ClinicShiftAccessFilter())
