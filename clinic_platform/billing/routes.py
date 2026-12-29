"""Versioned API for sandbox checkout, scoped statements and refund approval."""

import base64
import binascii
from datetime import date, datetime
import json
import logging
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from clinic_platform.identity.routes import OVERRIDE_HEADERS, _locale, _parse_if_match
from clinic_platform.identity.sessions import IdentityError, SESSION_COOKIE
from .service import BillingError, Caller


router = APIRouter(prefix="/api/v1")
BRANCH = "/clinics/{clinic_id}/branches/{branch_id}"
PAYMENTS = "/me/payments"
MESSAGES = {
    "unauthorized": ("Sign in to check this payment.", "سجّل دخولك علشان تراجع الدفع."),
    "not_found": ("This payment record is unavailable.", "سجل الدفع ده مش متاح."),
    "forbidden": ("You do not have permission for this action.", "مش مسموح لك تعمل الإجراء ده."),
    "mfa_required": ("Verify your identity again to approve the refund.", "أكّد هويتك تاني علشان تعتمد الاسترداد."),
    "self_approval_forbidden": ("Another authorized reviewer must approve this refund.", "لازم مراجع تاني عنده صلاحية يعتمد الاسترداد."),
    "over_refund": ("The request exceeds the remaining refundable amount.", "المبلغ أكبر من الرصيد اللي ممكن تسترده."),
    "stale_revision": ("The record changed. Reload to check the current terms.", "السجل اتغيّر. حدّث الصفحة وراجع الشروط الحالية."),
    "expired": ("The appointment hold expired. Select another time.", "الحجز المؤقت انتهى. اختار ميعاد تاني."),
    "conflict": ("Check the current payment status before trying again.", "راجع حالة الدفع الحالية قبل ما تحاول تاني."),
    "idempotency_mismatch": ("This request key was used with different details.", "مفتاح الطلب اتستخدم ببيانات مختلفة."),
    "amount_mismatch": ("The sandbox amount did not match the quote.", "مبلغ الدفع التجريبي مختلف عن المبلغ المعروض."),
    "invalid_event": ("The sandbox event could not be verified.", "تعذّر التحقق من حدث الدفع التجريبي."),
    "validation_error": ("Check the payment details.", "راجع بيانات الدفع."),
    "unavailable": ("Payment verification is unavailable. Check again later.", "التحقق من الدفع مش متاح دلوقتي. راجع الحالة بعدين."),
}


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CheckoutBody(StrictBody):
    hold_id: UUID
    invoice_id: UUID | None = None
    expected_amount_minor: int = Field(strict=True, ge=1, le=10**12)
    agreed_to_terms: Literal[True]


class SimulateBody(StrictBody):
    outcome: Literal["captured", "failed"]


class RefundBody(StrictBody):
    checkout_id: UUID
    amount_minor: int = Field(strict=True, ge=1, le=10**12)
    reason_code: Literal["duplicate_charge", "expired_hold", "cancellation", "approved_adjustment"]


def _reply(request, payload, status=200):
    locale = _locale(request.headers.get("Accept-Language", ""))
    return JSONResponse(payload, status_code=status, headers={
        "Cache-Control": "no-store", "Content-Language": locale, "Vary": "Accept-Language",
    })


def _failure(request, exc):
    message = MESSAGES.get(exc.code, MESSAGES["unavailable"])[
        _locale(request.headers.get("Accept-Language", "")) == "ar-EG"
    ]
    return _reply(request, {
        "error": {"code": exc.code, "message": message},
        "request_id": request.state.request_id,
    }, exc.status)


def _inputs(request, *, provider=False):
    if any(header in request.headers for header in OVERRIDE_HEADERS):
        raise BillingError("validation_error")
    service = getattr(request.app.state, "sandbox_billing", None)
    if service is None:
        raise BillingError("unavailable")
    actor = Caller(
        request.cookies.get(SESSION_COOKIE) if not provider else None,
        request.headers.get("X-CSRF-Token"), request.headers.get("Origin"), request.state.request_id,
    )
    return service, actor


def _revision(request):
    try:
        return _parse_if_match(request.headers.get("If-Match"))
    except IdentityError as exc:
        raise BillingError(exc.code) from None


def _key(request):
    key = request.headers.get("Idempotency-Key", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", key):
        raise BillingError("validation_error")
    return key


def _cursor(value):
    if value is None:
        return None, None
    try:
        raw = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4)).decode()
        created, item = json.loads(raw)
        before = datetime.fromisoformat(created)
        if before.tzinfo is None:
            raise ValueError
        return before, UUID(item)
    except (ValueError, TypeError, binascii.Error):
        raise BillingError("validation_error") from None


@router.get("/me/payment-quotes/{hold_id}")
def quote(request: Request, hold_id: UUID):
    try:
        service, actor = _inputs(request)
        return _reply(request, service.quote(hold_id, actor))
    except BillingError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/checkout")
def checkout(request: Request, clinic_id: UUID, branch_id: UUID, body: CheckoutBody):
    try:
        service, actor = _inputs(request)
        data = {**body.model_dump(mode="json"), "revision": _revision(request)}
        result = service.checkout(clinic_id, branch_id, data, actor, _key(request))
        return _reply(request, result, 200 if result["replayed"] else 201)
    except BillingError as exc:
        return _failure(request, exc)


@router.get(PAYMENTS)
def payment_history(request: Request, limit: int = Query(default=25, ge=1, le=100),
                    cursor: str | None = Query(default=None, max_length=200)):
    try:
        service, actor = _inputs(request)
        before, item = _cursor(cursor)
        items = service.payment_read(actor, limit=limit + 1, before=before, cursor=item)["items"]
        next_cursor = None
        if len(items) > limit:
            items = items[:limit]
            marker = json.dumps([items[-1]["created_at"], items[-1]["id"]]).encode()
            next_cursor = base64.urlsafe_b64encode(marker).decode().rstrip("=")
        return _reply(request, {"items": items, "next_cursor": next_cursor})
    except BillingError as exc:
        return _failure(request, exc)


@router.get(PAYMENTS + "/{payment_id}")
def payment_status(request: Request, payment_id: UUID):
    try:
        service, actor = _inputs(request)
        return _reply(request, service.payment_read(actor, payment_id))
    except BillingError as exc:
        return _failure(request, exc)


@router.post(PAYMENTS + "/{payment_id}/confirm")
def confirm(request: Request, payment_id: UUID):
    try:
        service, actor = _inputs(request)
        return _reply(request, service.confirm(payment_id, actor))
    except BillingError as exc:
        return _failure(request, exc)


@router.post(PAYMENTS + "/{payment_id}/simulate")
def simulate(request: Request, payment_id: UUID, body: SimulateBody):
    try:
        service, actor = _inputs(request)
        return _reply(request, service.simulate(payment_id, body.outcome, actor))
    except BillingError as exc:
        return _failure(request, exc)


@router.post("/callbacks/payments/sandbox")
async def receive(request: Request):
    try:
        service, actor = _inputs(request, provider=True)
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 4096:
                raise BillingError("validation_error")
            body.extend(chunk)
        result = await run_in_threadpool(service.receive, bytes(body), request.headers.get("X-Sandbox-Time", ""),
                                         request.headers.get("X-Sandbox-Signature", ""), actor)
        return _reply(request, result)
    except BillingError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/refunds")
def request_refund(request: Request, clinic_id: UUID, branch_id: UUID, body: RefundBody):
    try:
        service, actor = _inputs(request)
        result = service.request_refund(clinic_id, branch_id, body.model_dump(mode="json"), actor, _key(request))
        return _reply(request, result, 200 if result["replayed"] else 201)
    except BillingError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/refunds/{refund_id}/approve")
def approve_refund(request: Request, clinic_id: UUID, branch_id: UUID, refund_id: UUID):
    try:
        service, actor = _inputs(request)
        result = service.approve_refund(clinic_id, branch_id, refund_id, _revision(request), actor)
        return _reply(request, result)
    except BillingError as exc:
        return _failure(request, exc)


@router.get(BRANCH + "/settlements")
def settlement(request: Request, clinic_id: UUID, branch_id: UUID, day: date | None = None):
    try:
        service, actor = _inputs(request)
        return _reply(request, service.settlement(clinic_id, branch_id, day, actor))
    except BillingError as exc:
        return _failure(request, exc)


@router.get("/admin/payments")
def admin_exceptions(request: Request):
    try:
        service, actor = _inputs(request)
        return _reply(request, service.admin_exceptions(actor))
    except BillingError as exc:
        return _failure(request, exc)


class BillingAccessFilter(logging.Filter):
    _path = re.compile(r"^(.*/?api/v1)/(?:me/payment(?:s|-quotes)|callbacks/payments|admin/payments|"
                       r"clinics/[^/]+/branches/[^/]+/(?:checkout|refunds|settlements))(?:[/?.]|$)")

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) == 5:
            address, method, path, version, status = record.args
            if isinstance(path, str) and self._path.match(path):
                record.args = (address, method, "/api/v1/[payment]", version, status)
        return True


def redact_billing_access_logs():
    access_log = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, BillingAccessFilter) for item in access_log.filters):
        access_log.addFilter(BillingAccessFilter())
