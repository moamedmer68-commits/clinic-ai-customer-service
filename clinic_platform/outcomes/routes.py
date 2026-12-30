"""Bilingual, flag-gated review and report routes."""

from datetime import date
import logging
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import Field

from clinic_platform.billing.routes import StrictBody, _reply, _revision
from clinic_platform.billing.service import BillingError, Caller
from clinic_platform.identity.routes import OVERRIDE_HEADERS, _locale
from clinic_platform.identity.sessions import SESSION_COOKIE


router = APIRouter(prefix="/api/v1")
BRANCH = "/clinics/{clinic_id}/branches/{branch_id}"
ERRORS = {
    "unauthorized": ("Sign in to continue.", "سجّل الدخول للمتابعة."),
    "forbidden": ("This operation requires additional authority.", "الإجراء ده محتاج صلاحية إضافية."),
    "mfa_required": ("Verify your identity again.", "أكّد هويتك تاني."),
    "not_found": ("This record is unavailable.", "السجل ده مش متاح."),
    "conflict": ("Check whether this review has already been submitted or decided.", "راجع إذا كان التقييم اتسجّل أو اتحسم."),
    "stale_revision": ("Refresh to review the current revision.", "حدّث الصفحة وراجع النسخة الحالية."),
    "validation_error": ("Check the supplied review or report criteria.", "راجع بيانات التقييم أو شروط التقرير."),
    "unavailable": ("This view is temporarily unavailable.", "الصفحة دي مش متاحة مؤقتًا."),
}


class Review(StrictBody):
    stars: int = Field(strict=True, ge=1, le=5)
    comment: str | None = Field(default=None, max_length=2000)


class Complaint(StrictBody):
    reason: Literal["privacy", "eligibility", "content"]


class Appeal(StrictBody):
    previous_case_id: UUID


class Moderation(StrictBody):
    accept: bool
    reason: Literal["eligible", "privacy", "eligibility", "content", "dismissed"]


def _inputs(request):
    if any(header in request.headers for header in OVERRIDE_HEADERS):
        raise BillingError("validation_error")
    service = getattr(request.app.state, "outcomes", None)
    if service is None:
        raise BillingError("unavailable")
    return service, Caller(request.cookies.get(SESSION_COOKIE), request.headers.get("X-CSRF-Token"),
                           request.headers.get("Origin"), request.state.request_id)


def _error(request, exc):
    ar = _locale(request.headers.get("Accept-Language", "")) == "ar-EG"
    return _reply(request, {"error": {"code": exc.code, "message": ERRORS.get(exc.code, ERRORS["unavailable"])[ar]},
                            "request_id": request.state.request_id}, exc.status)


def _review(request, action, payload, status=200):
    try:
        service, actor = _inputs(request)
        if action == "decide":
            payload["revision"] = _revision(request)
        result = service.review(action, payload, actor)
        response = _reply(request, result, status)
        if "version" in result:
            response.headers["ETag"] = f'"{result["version"]}"'
        return response
    except BillingError as exc:
        return _error(request, exc)


@router.post(BRANCH + "/appointments/{appointment_id}/review")
def submit(request: Request, clinic_id: UUID, branch_id: UUID, appointment_id: UUID, body: Review):
    return _review(request, "submit", {**body.model_dump(mode="json"), "appointment_id": str(appointment_id),
                   "clinic_id": str(clinic_id), "branch_id": str(branch_id)}, 201)


@router.post("/reviews/{review_id}/reports")
def complain(request: Request, review_id: UUID, body: Complaint):
    return _review(request, "complaint", {"review_id": str(review_id), "reason": body.reason}, 201)


@router.post("/reviews/{review_id}/appeals")
def appeal(request: Request, review_id: UUID, body: Appeal):
    return _review(request, "appeal", {"review_id": str(review_id), **body.model_dump(mode="json")}, 201)


@router.get("/admin/moderation")
def queue(request: Request):
    return _review(request, "queue", {})


@router.get(BRANCH + "/reviews")
def staff_reviews(request: Request, clinic_id: UUID, branch_id: UUID):
    return _review(request, "staff_reviews", {"clinic_id": str(clinic_id), "branch_id": str(branch_id)})


@router.post("/admin/moderation/{case_id}/decision")
def decide(request: Request, case_id: UUID, body: Moderation):
    return _review(request, "decide", {**body.model_dump(mode="json"), "case_id": str(case_id)})


def _report(request, clinic, branch, measure, month):
    try:
        service, actor = _inputs(request)
        if measure in {"cost", "usage"} and request.app.state.grounded_reception is None:
            raise BillingError("unavailable")
        if measure == "settlement" and request.app.state.sandbox_billing is None:
            raise BillingError("unavailable")
        return _reply(request, service.report(clinic, branch, measure, month, actor))
    except BillingError as exc:
        return _error(request, exc)


@router.get(BRANCH + "/reports/{measure}")
def branch_report(request: Request, clinic_id: UUID, branch_id: UUID,
                  measure: Literal["attendance", "performance", "revenue", "staff"], month: date | None = None):
    return _report(request, clinic_id, branch_id, measure, month)


@router.get("/clinics/{clinic_id}/reports/usage")
def usage(request: Request, clinic_id: UUID, month: date | None = None):
    return _report(request, clinic_id, None, "usage", month)


@router.get("/admin/reports/{measure}")
def platform_report(request: Request, measure: Literal["growth", "cost", "settlement"], month: date | None = None):
    return _report(request, None, None, measure, month)


class OutcomesAccessFilter(logging.Filter):
    _path = re.compile(r"^/api/v1/(?:admin/(?:moderation|reports)|reviews|clinics/[^/?]+/(?:reports|branches/[^/?]+/"
                       r"(?:reports|reviews|appointments/[^/?]+/review)))(?:[/?.]|$)")

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) == 5:
            address, method, path, version, status = record.args
            if isinstance(path, str) and self._path.match(path):
                record.args = (address, method, "/api/v1/[outcomes]", version, status)
        return True


def redact_outcomes_access_logs():
    logger = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, OutcomesAccessFilter) for item in logger.filters):
        logger.addFilter(OutcomesAccessFilter())
