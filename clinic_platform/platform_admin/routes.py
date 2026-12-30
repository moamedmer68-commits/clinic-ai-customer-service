"""Versioned, default-off administration routes."""

import logging
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from clinic_platform.billing.routes import StrictBody, _key, _reply, _revision
from clinic_platform.billing.service import BillingError, Caller
from clinic_platform.identity.routes import OVERRIDE_HEADERS, _locale
from clinic_platform.identity.sessions import SESSION_COOKIE


router = APIRouter(prefix="/api/v1")
PREFIX = "/admin/platform"
View = Literal["overview", "decisions", "clinics", "doctors", "users", "catalog",
               "payments", "settings", "health", "audit", "privacy", "subscriptions", "analytics", "ai"]
MESSAGES = {
    "unauthorized": ("Sign in to the administration workspace.", "سجّل دخولك لمساحة الإدارة."),
    "forbidden": ("You do not have permission for this action.", "الإجراء ده مش مسموح لك."),
    "mfa_required": ("Verify your identity again before deciding.", "أكّد هويتك تاني قبل اتخاذ القرار."),
    "self_approval_forbidden": ("Another authorized reviewer must decide.", "لازم مراجع تاني عنده صلاحية يتخذ القرار."),
    "not_found": ("This record is unavailable.", "السجل ده مش متاح."),
    "conflict": ("Review the current decision before trying again.", "راجع القرار الحالي قبل ما تحاول تاني."),
    "stale_revision": ("The record changed. Reload and review the current revision.", "السجل اتغيّر. حدّث الصفحة وراجع النسخة الحالية."),
    "expired": ("This proposal expired.", "مدة الاقتراح انتهت."),
    "validation_error": ("Check the decision details.", "راجع بيانات القرار."),
    "unavailable": ("The administration workspace is temporarily unavailable.", "مساحة الإدارة مش متاحة مؤقتًا."),
}


class Proposal(StrictBody):
    action: Literal["suspend", "reopen", "enable_publication", "disable_publication", "rollback"]
    reason_code: Literal["verification", "continuity", "policy", "rollback"]
    rollback_of: UUID | None = None


class Decision(StrictBody):
    decision: Literal["apply", "decline"]


class Branding(StrictBody):
    theme: Literal["default", "navy", "forest"]


class AuditExport(StrictBody):
    purpose: Literal["decision_review", "compliance_review"]


def _run(request, action, target, body=None):
    try:
        if any(header in request.headers for header in OVERRIDE_HEADERS):
            raise BillingError("validation_error")
        service = getattr(request.app.state, "platform_admin", None)
        if service is None:
            raise BillingError("unavailable")
        actor = Caller(request.cookies.get(SESSION_COOKIE), request.headers.get("X-CSRF-Token"),
                      request.headers.get("Origin"), request.state.request_id)
        payload = None
        if body is not None:
            payload = {**body.model_dump(mode="json"), "key": _key(request)}
            if action != "export_create":
                payload["revision"] = _revision(request)
        result = service.execute(action, target, actor, payload)
        response = _reply(request, result)
        if "version" in result:
            response.headers["ETag"] = f'"{result["version"]}"'
        return response
    except BillingError as exc:
        ar = _locale(request.headers.get("Accept-Language", "")) == "ar-EG"
        return _reply(request, {"error": {"code": exc.code, "message": MESSAGES.get(exc.code, MESSAGES["unavailable"])[ar]},
                                "request_id": request.state.request_id}, exc.status)


@router.get(PREFIX + "/{view}")
def read(request: Request, view: View):
    if view == "subscriptions" and getattr(request.app.state, "subscriptions", None) is None:
        raise HTTPException(status_code=404)
    return _run(request, "read", view)


@router.post(PREFIX + "/clinics/{clinic_id}/decisions")
def propose(request: Request, clinic_id: UUID, body: Proposal):
    return _run(request, "propose", clinic_id, body)


@router.post(PREFIX + "/settings/decisions")
def propose_platform_setting(request: Request, body: Proposal):
    return _run(request, "propose", None, body)


@router.post(PREFIX + "/decisions/{decision_id}")
def decide(request: Request, decision_id: UUID, body: Decision):
    return _run(request, "decide", decision_id, body)


@router.patch("/clinics/{clinic_id}/branding")
def branding(request: Request, clinic_id: UUID, body: Branding):
    return _run(request, "branding", clinic_id, body)


@router.post(PREFIX + "/audit/exports")
def create_export(request: Request, body: AuditExport):
    return _run(request, "export_create", None, body)


@router.post(PREFIX + "/audit/exports/{export_id}/download")
def download_export(request: Request, export_id: UUID):
    return _run(request, "export_download", export_id)


@router.post(PREFIX + "/audit/exports/{export_id}/revoke")
def revoke_export(request: Request, export_id: UUID):
    return _run(request, "export_revoke", export_id)


class PlatformAdminAccessFilter(logging.Filter):
    _path = re.compile(r"^/api/v1/(?:admin/platform|clinics/[^/?]+/branding)(?:[/?.]|$)")

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) == 5:
            address, method, path, version, status = record.args
            if isinstance(path, str) and self._path.match(path):
                record.args = (address, method, "/api/v1/admin/[platform]", version, status)
        return True


def redact_platform_admin_access_logs():
    access_log = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, PlatformAdminAccessFilter) for item in access_log.filters):
        access_log.addFilter(PlatformAdminAccessFilter())
