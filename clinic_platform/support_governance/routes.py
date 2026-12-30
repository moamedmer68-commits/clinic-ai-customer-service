"""Versioned HELP / AUD / ADM / MSG HTTP boundary for Feature 013 (OPS-02, default-off)."""

from __future__ import annotations

from datetime import datetime
import logging
import re
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from clinic_platform.identity.routes import OVERRIDE_HEADERS, _locale, _parse_if_match
from clinic_platform.identity.sessions import SESSION_COOKIE, IdentityError
from clinic_platform.support_governance.service import SupportGovernanceError


router = APIRouter(prefix="/api/v1")
BRANCH = "/clinics/{clinic_id}/branches/{branch_id}"
_IDEMPOTENCY_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,128}$")

_MESSAGES: dict[str, tuple[str, str]] = {
    "unauthorized": ("Authentication is required.", "يلزم تسجيل الدخول."),
    "forbidden": ("You do not have permission for this support governance action.", "مش مسموح لك تنفذ إجراء حوكمة الدعم ده."),
    "mfa_required": ("Fresh two-step verification is required for this approval.", "يلزم تحقق ثنائي حديث لتنفيذ الاعتماد ده."),
    "self_approval_forbidden": ("An independent approver is required; self-approval is not permitted.", "يلزم مراجع مستقل؛ الاعتماد الذاتي غير مسموح به."),
    "not_found": ("This support governance record is unavailable.", "سجل حوكمة الدعم ده غير متاح."),
    "conflict": ("This action conflicts with the current record state.", "الإجراء ده بيتعارض مع الحالة الحالية للسجل."),
    "idempotency_mismatch": ("This request key was already used with different details.", "مفتاح الطلب ده اتستخدم قبل كده ببيانات مختلفة."),
    "platform_ticket_metadata_only": ("Platform-only complaints remain metadata-only and cannot receive field-level clinic grants.", "شكاوى المنصة تظل بيانات وصفية فقط ولا يمكن منح صلاحية حقول عيادة لها."),
    "platform_kill_switch_active": ("A platform-wide kill switch blocks enabling this clinic feature flag.", "إيقاف المنصة العام يمنع تفعيل الإعداد ده على مستوى العيادة."),
    "stale_revision": ("This record changed elsewhere. Reload and try again.", "السجل اتغير في مكان تاني. حدّث الصفحة وحاول تاني."),
    "validation_error": ("Check the submitted details and try again.", "راجع البيانات المدخلة وحاول تاني."),
    "fallback_owner_unconfigured": (
        "Support intake is currently unavailable because no staffed owner is configured. Use the approved direct contact.",
        "استقبال طلبات الدعم غير متاح حالياً لعدم تعيين مسؤول مناوب. تواصل مباشرة عبر الرقم المعتمد.",
    ),
    "unavailable": (
        "Support intake could not be saved right now. No case reference was created; please use the approved direct contact.",
        "تعذر حفظ طلب الدعم حالياً ولم يتم إنشاء رقم متابعة؛ يرجى التواصل مباشرة عبر الرقم المعتمد.",
    ),
}


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RoutingConfigBody(StrictBody):
    default_owner_id: UUID
    shift_manager_id: UUID
    staffed_hours: dict[str, Any] | None = None
    fallback_contact_ar: str = Field(min_length=3, max_length=300)
    fallback_contact_en: str = Field(min_length=3, max_length=300)
    urgent_sla_minutes: int = Field(default=15, ge=1, le=120)
    routine_sla_minutes: int = Field(default=480, ge=15, le=2880)


class CreateCaseBody(StrictBody):
    clinic_id: UUID | None = None
    branch_id: UUID | None = None
    appointment_id: UUID | None = None
    conversation_id: UUID | None = None
    kind: Literal[
        "booking_issue", "reschedule_help", "cancellation_help",
        "account_help", "clinic_feedback", "handoff",
    ] = "handoff"
    priority: Literal["urgent", "routine"] = "routine"
    summary: str = Field(min_length=1, max_length=1000)
    locale: Literal["ar-EG", "en-EG"] = "en-EG"
    delivery_channel: Literal["in_app", "sms", "email", "whatsapp"] = "in_app"


class CreateBranchHandoffBody(StrictBody):
    appointment_id: UUID | None = None
    conversation_id: UUID | None = None
    kind: Literal[
        "booking_issue", "reschedule_help", "cancellation_help",
        "account_help", "clinic_feedback", "handoff",
    ] = "handoff"
    priority: Literal["urgent", "routine"] = "urgent"
    summary: str = Field(min_length=1, max_length=1000)
    locale: Literal["ar-EG", "en-EG"] = "en-EG"
    delivery_channel: Literal["in_app", "sms", "email", "whatsapp"] = "in_app"


class ContactEvidenceBody(StrictBody):
    channel: Literal["phone", "sms", "email", "whatsapp", "in_person", "in_app"]
    provider_ref: str = Field(min_length=1, max_length=128)
    contacted_at: datetime


class UpdateCaseBody(StrictBody):
    status: Literal["acknowledged", "resolved", "cancelled"] | None = None
    assigned_to: UUID | None = None
    contact_evidence: ContactEvidenceBody | None = None
    resolution_note: str | None = Field(default=None, max_length=1000)


class AddReplyBody(StrictBody):
    audience: Literal["requester", "internal"] = "requester"
    body: str = Field(min_length=1, max_length=2000)


class EscalateOverdueBody(StrictBody):
    clinic_id: UUID | None = None
    branch_id: UUID | None = None
    as_of: datetime | None = None


class CreateGrantBody(StrictBody):
    user_id: UUID
    verbs: list[Literal["read_case_fields", "read_audit_metadata", "read_appointment_summary"]] = Field(min_length=1)
    fields: list[Literal[
        "patient_display_name", "appointment_reference", "branch_contact", "delivery_status", "audit_metadata"
    ]] = Field(min_length=1)
    reason: str = Field(min_length=3, max_length=500)
    ttl_minutes: int = Field(ge=1, le=30)


class RevokeGrantBody(StrictBody):
    reason: str | None = Field(default=None, max_length=500)


class NotificationRetryBody(StrictBody):
    provider_outcome: Literal["delivered", "failed"] = "delivered"
    provider_ref: str | None = Field(default=None, max_length=128)
    error_code: str | None = Field(default=None, max_length=64)


class UpsertFeatureFlagBody(StrictBody):
    clinic_id: UUID | None = None
    key: str = Field(pattern=r"^[a-z0-9._-]+$")
    enabled: bool
    audience: dict[str, Any] = Field(default_factory=dict)
    expires_at: datetime | None = None
    requested_by: UUID | None = None
    reason: str = Field(min_length=3, max_length=500)


def _failure(request: Request, exc: SupportGovernanceError) -> JSONResponse:
    locale = _locale(request.headers.get("accept-language", ""))
    ar = locale == "ar-EG"
    en_msg, ar_msg = _MESSAGES.get(exc.detail_code, _MESSAGES.get(exc.code, _MESSAGES["unavailable"]))
    body: dict[str, Any] = {
        "error": {
            "code": exc.detail_code,
            "message": ar_msg if ar else en_msg,
        },
        "request_id": request.state.request_id,
    }
    if exc.extra:
        body.update(exc.extra)
    response = JSONResponse(body, status_code=exc.status)
    response.headers.update({"Cache-Control": "no-store", "Content-Language": locale, "Vary": "Accept-Language"})
    return response


def _service(request: Request):
    if any(name in request.headers for name in OVERRIDE_HEADERS):
        raise SupportGovernanceError("validation_error")
    svc = getattr(request.app.state, "support_governance", None)
    if svc is None:
        raise SupportGovernanceError("unavailable")
    return svc


def _idempotency_key(request: Request) -> str:
    key = request.headers.get("idempotency-key", "")
    if not _IDEMPOTENCY_PATTERN.fullmatch(key):
        raise SupportGovernanceError("validation_error")
    return key


def _if_match(request: Request) -> int:
    try:
        return _parse_if_match(request.headers.get("if-match"))
    except IdentityError as exc:
        raise SupportGovernanceError(exc.code) from None


def _optional_if_match(request: Request) -> int | None:
    raw = request.headers.get("if-match")
    if raw is None:
        return None
    return _if_match(request)


def _json_response(request: Request, payload: dict, status_code: int = 200, etag: int | None = None) -> JSONResponse:
    locale = _locale(request.headers.get("accept-language", ""))
    response = JSONResponse(payload, status_code=status_code)
    response.headers.update({"Cache-Control": "no-store", "Content-Language": locale, "Vary": "Accept-Language"})
    if etag is not None:
        response.headers["ETag"] = f'"{etag}"'
    return response


# ----------------------------------------------------------------------
# Routing config & US1/US2/US3 Support cases + grants
# ----------------------------------------------------------------------

@router.put(BRANCH + "/support-routing")
def put_branch_routing_config(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    body: RoutingConfigBody,
):
    try:
        svc = _service(request)
        result = svc.upsert_routing_config(
            clinic_id,
            branch_id,
            body.model_dump(mode="json"),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200, etag=result.get("version"))
    except SupportGovernanceError as exc:
        return _failure(request, exc)


@router.post("/support/cases")
def create_support_case(request: Request, body: CreateCaseBody):
    try:
        svc = _service(request)
        result = svc.create_case(
            body.model_dump(mode="json"),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        case = result.get("case") or {}
        return _json_response(request, result, status_code=int(result.get("status_code", 201)), etag=case.get("version"))
    except SupportGovernanceError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/handoffs")
def create_branch_handoff(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    body: CreateBranchHandoffBody,
):
    try:
        svc = _service(request)
        payload = body.model_dump(mode="json")
        payload["clinic_id"] = str(clinic_id)
        payload["branch_id"] = str(branch_id)
        result = svc.create_case(
            payload,
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        case = result.get("case") or {}
        return _json_response(request, result, status_code=int(result.get("status_code", 201)), etag=case.get("version"))
    except SupportGovernanceError as exc:
        return _failure(request, exc)


@router.get("/support/cases")
def list_support_cases(
    request: Request,
    clinic_id: UUID | None = Query(default=None),
    branch_id: UUID | None = Query(default=None),
    status: str | None = Query(default=None),
    overdue_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=100),
):
    try:
        svc = _service(request)
        result = svc.list_cases(
            clinic_id=clinic_id,
            branch_id=branch_id,
            status=status,
            overdue_only=overdue_only,
            limit=limit,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except SupportGovernanceError as exc:
        return _failure(request, exc)


@router.post("/support/cases/escalate-overdue")
def escalate_overdue_cases(request: Request, body: EscalateOverdueBody | None = None):
    try:
        svc = _service(request)
        result = svc.escalate_overdue(
            (body or EscalateOverdueBody()).model_dump(mode="json"),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except SupportGovernanceError as exc:
        return _failure(request, exc)


@router.get("/support/cases/{case_id}")
def get_support_case(request: Request, case_id: UUID):
    try:
        svc = _service(request)
        result = svc.get_case(
            case_id,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200, etag=result.get("version"))
    except SupportGovernanceError as exc:
        return _failure(request, exc)


@router.patch("/support/cases/{case_id}")
def patch_support_case(request: Request, case_id: UUID, body: UpdateCaseBody):
    try:
        svc = _service(request)
        result = svc.update_case(
            case_id,
            body.model_dump(mode="json"),
            expected_version=_if_match(request),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        case = result.get("case") or {}
        return _json_response(request, result, status_code=int(result.get("status_code", 200)), etag=case.get("version"))
    except SupportGovernanceError as exc:
        return _failure(request, exc)


@router.post("/support/cases/{case_id}/replies")
def post_support_case_reply(request: Request, case_id: UUID, body: AddReplyBody):
    try:
        svc = _service(request)
        result = svc.add_reply(
            case_id,
            body.model_dump(mode="json"),
            expected_version=_if_match(request),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        case = result.get("case") or {}
        return _json_response(request, result, status_code=int(result.get("status_code", 201)), etag=case.get("version"))
    except SupportGovernanceError as exc:
        return _failure(request, exc)


@router.post("/support/cases/{case_id}/access")
def post_support_case_access(request: Request, case_id: UUID, body: CreateGrantBody):
    try:
        svc = _service(request)
        result = svc.create_grant(
            case_id,
            body.model_dump(mode="json"),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=int(result.get("status_code", 201)))
    except SupportGovernanceError as exc:
        return _failure(request, exc)


@router.post("/support/grants/{grant_id}/revoke")
def post_revoke_support_grant(request: Request, grant_id: UUID, body: RevokeGrantBody | None = None):
    try:
        svc = _service(request)
        result = svc.revoke_grant(
            grant_id,
            (body or RevokeGrantBody()).model_dump(mode="json"),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except SupportGovernanceError as exc:
        return _failure(request, exc)


# ----------------------------------------------------------------------
# R07 alerts/notices, T12 notification retry, R06 branch activity
# ----------------------------------------------------------------------

@router.get(BRANCH + "/alerts")
def get_branch_alerts(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    limit: int = Query(default=50, ge=1, le=100),
):
    try:
        svc = _service(request)
        result = svc.list_branch_alerts(
            clinic_id,
            branch_id,
            limit=limit,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except SupportGovernanceError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/alerts/{alert_id}/ack")
def ack_branch_alert(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID,
    alert_id: UUID,
):
    try:
        svc = _service(request)
        result = svc.ack_branch_alert(
            clinic_id,
            branch_id,
            alert_id,
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except SupportGovernanceError as exc:
        return _failure(request, exc)


@router.post("/support/notifications/{notification_id}/retry")
def retry_support_notification(
    request: Request,
    notification_id: UUID,
    body: NotificationRetryBody,
):
    try:
        svc = _service(request)
        result = svc.process_notification_retry(
            notification_id,
            body.model_dump(mode="json"),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except SupportGovernanceError as exc:
        return _failure(request, exc)


@router.get("/clinics/{clinic_id}/audit")
def get_clinic_audit(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID | None = Query(default=None),
    actor_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
):
    try:
        svc = _service(request)
        result = svc.list_clinic_audit(
            clinic_id,
            branch_id=branch_id,
            actor_filter=actor_id,
            limit=limit,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except SupportGovernanceError as exc:
        return _failure(request, exc)


# ----------------------------------------------------------------------
# Minimum pilot platform oversight (A01, A04, A10, A11, A12)
# ----------------------------------------------------------------------

@router.get("/admin/overview")
def get_admin_overview(request: Request):
    try:
        svc = _service(request)
        result = svc.get_admin_overview(
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except SupportGovernanceError as exc:
        return _failure(request, exc)


@router.get("/admin/health")
def get_admin_health(request: Request):
    try:
        svc = _service(request)
        ai_ok = getattr(request.app.state, "graph", None) is not None
        result = svc.get_admin_health(
            ai_available=ai_ok,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except SupportGovernanceError as exc:
        return _failure(request, exc)


@router.get("/admin/settings/flags")
def get_admin_flags(request: Request):
    try:
        svc = _service(request)
        result = svc.list_feature_flags(
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except SupportGovernanceError as exc:
        return _failure(request, exc)


@router.put("/admin/settings/flags")
def put_admin_flag(request: Request, body: UpsertFeatureFlagBody):
    try:
        svc = _service(request)
        if getattr(request.app.state, "platform_admin", None) is not None and body.key == "clinic.published":
            raise SupportGovernanceError("forbidden")
        result = svc.upsert_feature_flag(
            body.model_dump(mode="json"),
            expected_version=_optional_if_match(request),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        flag = result.get("flag") or {}
        return _json_response(request, result, status_code=200, etag=flag.get("version"))
    except SupportGovernanceError as exc:
        return _failure(request, exc)


@router.get("/admin/audit")
def get_admin_audit(
    request: Request,
    clinic_id: UUID | None = Query(default=None),
    ticket_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
):
    try:
        svc = _service(request)
        result = svc.list_admin_audit(
            clinic_id=clinic_id,
            ticket_id=ticket_id,
            limit=limit,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except SupportGovernanceError as exc:
        return _failure(request, exc)


@router.get("/admin/users")
def get_admin_users(
    request: Request,
    q: str | None = Query(default=None, max_length=80),
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
):
    try:
        svc = _service(request)
        result = svc.list_admin_users(
            q=q,
            status=status,
            limit=limit,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except SupportGovernanceError as exc:
        return _failure(request, exc)


class SupportGovernanceAccessFilter(logging.Filter):
    """Strip ticket/grant/clinic/branch/alert/user IDs & query strings from access logs."""

    _SUPPORT_PATTERN = re.compile(
        r"/api/v1/support/(cases|grants|notifications)(?:/[^/]+(/(replies|access|revoke|retry))?)?"
    )
    _BRANCH_PATTERN = re.compile(
        r"/api/v1/clinics/[^/]+/branches/[^/]+/(handoffs|alerts|support-routing)(?:/[^/]+(/ack)?)?"
    )
    _CLINIC_AUDIT_PATTERN = re.compile(r"/api/v1/clinics/[^/]+/audit")
    _ADMIN_PATTERN = re.compile(r"/api/v1/admin/(overview|health|settings/flags|audit|users)")

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            raw = args[2]
            path = raw.partition("?")[0]
            if path == "/api/v1/support/cases/escalate-overdue":
                record.args = (*args[:2], path, *args[3:])
                return True
            m = self._SUPPORT_PATTERN.fullmatch(path)
            if m:
                kind = m.group(1)
                action = m.group(2) or ""
                has_id = path.count("/") >= 5
                tail = ("/{id}" + action) if has_id else ""
                record.args = (*args[:2], f"/api/v1/support/{kind}{tail}", *args[3:])
                return True
            m = self._BRANCH_PATTERN.fullmatch(path)
            if m:
                kind = m.group(1)
                action = m.group(2) or ""
                has_id = path.count("/") >= 8
                tail = ("/{id}" + action) if has_id else ""
                record.args = (*args[:2], f"/api/v1/clinics/{{id}}/branches/{{id}}/{kind}{tail}", *args[3:])
                return True
            if self._CLINIC_AUDIT_PATTERN.fullmatch(path):
                record.args = (*args[:2], "/api/v1/clinics/{id}/audit", *args[3:])
                return True
            m = self._ADMIN_PATTERN.fullmatch(path)
            if m:
                record.args = (*args[:2], f"/api/v1/admin/{m.group(1)}", *args[3:])
                return True
        return True


def redact_support_governance_access_logs() -> None:
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, SupportGovernanceAccessFilter) for f in access.filters):
        access.addFilter(SupportGovernanceAccessFilter())
