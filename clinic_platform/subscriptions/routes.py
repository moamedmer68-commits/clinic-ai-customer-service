"""Owner-facing subscription API and separate sandbox callback namespace."""

import logging
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from clinic_platform.billing.routes import StrictBody, _key, _reply, _revision
from clinic_platform.billing.service import BillingError, Caller
from clinic_platform.identity.routes import OVERRIDE_HEADERS, _locale
from clinic_platform.identity.sessions import SESSION_COOKIE


router = APIRouter(prefix="/api/v1")
CLINIC = "/clinics/{clinic_id}"
SUBSCRIPTION = CLINIC + "/subscription"
MESSAGES = {
    "unauthorized": ("Sign in to your clinic account.", "سجّل الدخول بحساب العيادة."),
    "not_found": ("This subscription record is unavailable.", "سجل الاشتراك ده مش متاح."),
    "forbidden": ("You do not have permission for this action.", "الإجراء ده مش مسموح لك."),
    "mfa_required": ("Verify your identity again before confirming.", "أكّد هويتك تاني قبل التأكيد."),
    "stale_revision": ("Reload to check the current terms.", "حدّث الصفحة لمراجعة الشروط الحالية."),
    "expired": ("This quote expired. Request a new one.", "عرض السعر انتهى. اطلب عرض جديد."),
    "conflict": ("Check your current subscription and invoices.", "راجع الاشتراك الحالي والفواتير."),
    "idempotency_mismatch": ("This request key was already used with different terms.",
                             "مفتاح الطلب ده اتستخدم قبل كده بشروط مختلفة."),
    "validation_error": ("Check the subscription details.", "راجع بيانات الاشتراك."),
    "unavailable": ("Subscriptions are temporarily unavailable.", "الاشتراكات مش متاحة مؤقتًا."),
    "invalid_event": ("The sandbox event could not be verified.", "تعذّر التحقق من حدث الدفع التجريبي."),
}


class QuoteBody(StrictBody):
    plan_code: Literal["free", "basic", "professional", "premium"]
    trial: bool = False
    renewal_opt_in: bool = False


class AcceptBody(StrictBody):
    quote_id: UUID
    agreed_to_terms: Literal[True]


class SimulationBody(StrictBody):
    outcome: Literal["captured", "failed"]


def _error(request, exc):
    ar = _locale(request.headers.get("Accept-Language", "")) == "ar-EG"
    message = MESSAGES.get(exc.code, MESSAGES["unavailable"])[ar]
    return _reply(request, {"error": {"code": exc.code, "message": message},
                            "request_id": request.state.request_id}, exc.status)


def _inputs(request, *, provider=False):
    if any(header in request.headers for header in OVERRIDE_HEADERS):
        raise BillingError("validation_error")
    service = getattr(request.app.state, "subscriptions", None)
    if service is None:
        raise BillingError("unavailable")
    actor = Caller(
        None if provider else request.cookies.get(SESSION_COOKIE),
        request.headers.get("X-CSRF-Token"), request.headers.get("Origin"), request.state.request_id,
    )
    return service, actor


def _owner(request, clinic_id, action, body=None, *, mutation=False):
    try:
        service, actor = _inputs(request)
        payload = body.model_dump(mode="json") if body is not None else {}
        key = None
        if mutation:
            payload["revision"] = _revision(request)
            key = _key(request)
        result = service.owner(clinic_id, action, actor, payload, key=key)
        response = _reply(request, result)
        if "version" in result:
            response.headers["ETag"] = f'"{result["version"]}"'
        return response
    except BillingError as exc:
        return _error(request, exc)


@router.get("/plans")
def catalog(request: Request):
    try:
        service, _ = _inputs(request, provider=True)
        return _reply(request, service.catalog())
    except BillingError as exc:
        return _error(request, exc)


@router.get("/subscriptions/workplaces")
def workplaces(request: Request):
    try:
        service, actor = _inputs(request)
        return _reply(request, service.workplaces(actor))
    except BillingError as exc:
        return _error(request, exc)


@router.get(SUBSCRIPTION)
def status(request: Request, clinic_id: UUID):
    return _owner(request, clinic_id, "status")


@router.get(CLINIC + "/usage")
def usage(request: Request, clinic_id: UUID):
    return _owner(request, clinic_id, "usage")


@router.get(SUBSCRIPTION + "/export")
def export(request: Request, clinic_id: UUID):
    return _owner(request, clinic_id, "export")


@router.post(SUBSCRIPTION + "/preview")
def preview(request: Request, clinic_id: UUID, body: QuoteBody):
    return _owner(request, clinic_id, "preview", body)


@router.post(SUBSCRIPTION + "/change")
def change(request: Request, clinic_id: UUID, body: AcceptBody):
    return _owner(request, clinic_id, "change", body, mutation=True)


@router.post(SUBSCRIPTION + "/checkout")
def checkout(request: Request, clinic_id: UUID, body: AcceptBody):
    return _owner(request, clinic_id, "checkout", body, mutation=True)


@router.post(SUBSCRIPTION + "/cancel")
def cancel(request: Request, clinic_id: UUID):
    return _owner(request, clinic_id, "cancel", mutation=True)


@router.post(SUBSCRIPTION + "/invoices/{invoice_id}/simulate")
def simulate(request: Request, clinic_id: UUID, invoice_id: UUID, body: SimulationBody):
    try:
        service, actor = _inputs(request)
        return _reply(request, service.simulate(clinic_id, invoice_id, body.outcome, actor))
    except BillingError as exc:
        return _error(request, exc)


@router.post("/callbacks/subscriptions/sandbox")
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
        return _error(request, exc)


class SubscriptionAccessFilter(logging.Filter):
    _path = re.compile(r"^/api/v1/(?:plans|subscriptions|clinics/[^/?]+/(?:subscription|usage)|callbacks/subscriptions)(?:[/?.]|$)")

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) == 5:
            address, method, path, version, status = record.args
            if isinstance(path, str) and self._path.match(path):
                record.args = (address, method, "/api/v1/[subscription]", version, status)
        return True


def redact_subscription_access_logs():
    access_log = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, SubscriptionAccessFilter) for item in access_log.filters):
        access_log.addFilter(SubscriptionAccessFilter())
