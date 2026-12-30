"""Default-off, independently named calendar sandbox routes."""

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
LINKS = "/clinics/{clinic_id}/integrations"
MESSAGES = {
    "unauthorized": ("Sign in or verify the callback source.", "سجّل الدخول أو تحقّق من مصدر الطلب."),
    "not_found": ("This connection is unavailable.", "الاتصال ده مش متاح."),
    "forbidden": ("You do not have permission for this connection.", "مش مسموح لك تستخدم الاتصال ده."),
    "mfa_required": ("Verify your identity again.", "أكّد هويتك تاني."),
    "conflict": ("The connection is already in use or the event requires review.", "الاتصال مستخدم أو الطلب محتاج مراجعة."),
    "expired": ("This request expired.", "مدة الطلب انتهت."),
    "stale_revision": ("Reload and review the current connection.", "حدّث الصفحة وراجع الاتصال الحالي."),
    "validation_error": ("Check the approved connection fields.", "راجع بيانات الاتصال المسموح بيها."),
    "unavailable": ("This channel is unavailable. Continue with manual booking.", "القناة مش متاحة. الحجز اليدوي متاح."),
}


class LinkRequest(StrictBody):
    branch_id: UUID
    consent_revision: Literal[1]
    approved_fields_only: Literal[True]


class ApprovalChecks(StrictBody):
    demand: Literal[True]
    privacy: Literal[True]
    cost: Literal[True]
    fallback: Literal[True]
    safety: Literal[True]


class Review(StrictBody):
    decision: Literal["approve", "decline"]
    checks: ApprovalChecks | None = None


def _failure(request, exc):
    ar = _locale(request.headers.get("Accept-Language", "")) == "ar-EG"
    return _reply(request, {"error": {"code": exc.code, "message": MESSAGES.get(exc.code, MESSAGES["unavailable"])[ar]},
                            "request_id": request.state.request_id}, exc.status)


def _inputs(request):
    if any(header in request.headers for header in OVERRIDE_HEADERS):
        raise BillingError("validation_error")
    service = getattr(request.app.state, "approved_channel", None)
    if service is None:
        raise BillingError("unavailable")
    return service, Caller(request.cookies.get(SESSION_COOKIE), request.headers.get("X-CSRF-Token"),
                           request.headers.get("Origin"), request.state.request_id)


def _action(request, action, clinic_id=None, payload=None, status=200):
    try:
        service, actor = _inputs(request)
        data = dict(payload or {})
        if action == "request":
            data["key"] = _key(request)
        if action in {"decide", "disconnect"}:
            data["revision"] = _revision(request)
        result = service.action(action, clinic_id, data, actor)
        response = _reply(request, result, status)
        if "revision" in result:
            response.headers["ETag"] = f'"{result["revision"]}"'
        return response
    except BillingError as exc:
        return _failure(request, exc)


@router.get("/integrations/workplaces")
def workplaces(request: Request):
    try:
        service, actor = _inputs(request)
        return _reply(request, service.workplaces(actor))
    except BillingError as exc:
        return _failure(request, exc)


@router.get(LINKS)
def list_links(request: Request, clinic_id: UUID):
    return _action(request, "read", clinic_id)


@router.post(LINKS)
def request_link(request: Request, clinic_id: UUID, body: LinkRequest):
    return _action(request, "request", clinic_id, body.model_dump(mode="json"), 201)


@router.delete(LINKS + "/{link_id}")
def disconnect(request: Request, clinic_id: UUID, link_id: UUID):
    return _action(request, "disconnect", clinic_id, {"link_id": str(link_id)})


@router.get("/admin/integrations")
def review_queue(request: Request):
    return _action(request, "queue")


@router.post("/admin/integrations/{link_id}/decision")
def review(request: Request, link_id: UUID, body: Review):
    return _action(request, "decide", payload={**body.model_dump(mode="json"), "link_id": str(link_id)})


@router.post("/callbacks/approved-channel/calendar")
async def receive(request: Request):
    try:
        service, _ = _inputs(request)
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 4096:
                raise BillingError("validation_error")
            body.extend(chunk)
        receipt = await run_in_threadpool(service.callback, bytes(body), request.headers.get("X-Calendar-Time", ""),
                                          request.headers.get("X-Calendar-Signature", ""), request.state.request_id)
        return _reply(request, receipt, 409 if receipt["status"] == "review_required" else 200)
    except BillingError as exc:
        return _failure(request, exc)


class ChannelAccessFilter(logging.Filter):
    _path = re.compile(r"^/api/v1/(?:clinics/[^/?]+/integrations|admin/integrations|integrations/workplaces|"
                       r"callbacks/approved-channel)(?:[/?.]|$)")

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) == 5:
            address, method, path, version, status = record.args
            if isinstance(path, str) and self._path.match(path):
                record.args = (address, method, "/api/v1/[approved-channel]", version, status)
        return True


def redact_approved_channel_access_logs():
    logger = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, ChannelAccessFilter) for item in logger.filters):
        logger.addFilter(ChannelAccessFilter())
