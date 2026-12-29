"""Versioned PAT-02 HTTP boundary for Feature 011 (default-off)."""

from __future__ import annotations

from datetime import datetime
import logging
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from clinic_platform.identity.routes import OVERRIDE_HEADERS, _locale
from clinic_platform.identity.sessions import SESSION_COOKIE
from clinic_platform.privacy.service import PrivacyError


router = APIRouter(prefix="/api/v1")
_IDEMPOTENCY_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,128}$")

_MESSAGES = {
    "unauthorized": ("Authentication is required.", "يلزم تسجيل الدخول."),
    "forbidden": ("You do not have permission for this privacy action.", "معندكش صلاحية لتنفيذ إجراء الخصوصية ده."),
    "mfa_required": ("Fresh identity verification is required before continuing.", "يلزم تأكيد هويتك من جديد قبل المتابعة."),
    "not_found": ("This privacy record is unavailable.", "سجل الخصوصية ده غير متاح."),
    "conflict": ("This privacy action conflicts with an existing record or state.", "الإجراء ده بيتعارض مع سجل أو حالة حالية."),
    "idempotency_mismatch": ("This request key was already used with different details.", "مفتاح الطلب ده اتستخدم قبل كده ببيانات مختلفة."),
    "expired": ("This export link has already been used, expired, or withdrawn.", "رابط التحميل ده اتستخدم قبل كده أو انتهت صلاحيته أو تم سحبه."),
    "stale_revision": ("This record changed elsewhere. Reload and try again.", "السجل اتحدث في مكان تاني. أعد التحميل وحاول تاني."),
    "validation_error": ("Check your request details and try again.", "راجع بيانات الطلب وحاول تاني."),
    "unavailable": ("Privacy service is temporarily unavailable. Try again shortly.", "خدمة الخصوصية غير متاحة مؤقتاً. حاول تاني بعد شوية."),
}


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ConsentBody(StrictBody):
    purpose: Literal[
        "terms", "privacy", "account_processing", "platform_support",
        "reminders", "clinic_updates", "feedback",
    ]
    decision: Literal["granted", "withdrawn"]
    policy_version: str = Field(default="2026-12-v1", min_length=1, max_length=64)


class ContactCorrectionBody(StrictBody):
    phone: str | None = Field(default=None, pattern=r"^\+[1-9][0-9]{7,14}$")
    display_name: str | None = Field(default=None, min_length=1, max_length=160)
    reason: str = Field(min_length=3, max_length=500)


class CreatePrivacyRequestBody(StrictBody):
    kind: Literal["export", "correction", "erasure"]
    note: str | None = Field(default=None, max_length=1000)


class AdminDecisionBody(StrictBody):
    decision: Literal["approve", "defer", "reject"]
    reason: str = Field(min_length=3, max_length=1000)


class CreateHoldBody(StrictBody):
    clinic_id: UUID | None = None
    subject_user_id: UUID | None = None
    resource_type: Literal[
        "invoice", "billing_record", "appointment", "patient", "file", "support_ticket", "privacy_request"
    ]
    resource_id: UUID
    authority_ref: str = Field(min_length=2, max_length=200)
    scope_reason: str = Field(min_length=3, max_length=1000)
    review_at: datetime


class ReleaseHoldBody(StrictBody):
    release_reason: str = Field(min_length=3, max_length=1000)


class CreateRetentionRuleBody(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    clinic_id: UUID | None = None
    data_class: Literal[
        "I", "A", "D", "M", "S", "J", "clinical_record", "billing_invoice", "export_archive", "support_case"
    ] = Field(alias="class")
    purpose: str = Field(min_length=2, max_length=120)
    days: int | None = Field(default=None, ge=1)
    disposition: Literal["erase", "anonymize", "archive_restricted", "retain_under_hold"]
    valid_from: datetime
    valid_until: datetime | None = None


class TombstoneReplayBody(StrictBody):
    subject_user_id: UUID | None = None


def _service(request: Request):
    if any(name in request.headers for name in OVERRIDE_HEADERS):
        raise PrivacyError("validation_error")
    svc = getattr(request.app.state, "privacy_rights", None)
    if svc is None:
        raise PrivacyError("unavailable")
    return svc


def _idempotency_key(request: Request) -> str:
    key = request.headers.get("idempotency-key", "")
    if not _IDEMPOTENCY_PATTERN.fullmatch(key):
        raise PrivacyError("validation_error")
    return key


def _json_response(request: Request, payload: dict, status_code: int = 200) -> JSONResponse:
    locale = _locale(request.headers.get("accept-language", ""))
    response = JSONResponse(payload, status_code=status_code)
    response.headers.update({"Cache-Control": "no-store", "Content-Language": locale, "Vary": "Accept-Language"})
    return response


def _failure(request: Request, exc: PrivacyError) -> JSONResponse:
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


# ----------------------------------------------------------------------
# Patient ME routes
# ----------------------------------------------------------------------

@router.get("/me/consents")
def get_my_consents(request: Request):
    try:
        svc = _service(request)
        payload = svc.list_consents(
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=200)
    except PrivacyError as exc:
        return _failure(request, exc)


@router.post("/me/consents")
def post_my_consent(request: Request, body: ConsentBody):
    try:
        svc = _service(request)
        result = svc.record_consent(
            body.model_dump(mode="json"),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=int(result.get("status_code", 201)))
    except PrivacyError as exc:
        return _failure(request, exc)


@router.post("/me/contact-correction")
def post_contact_correction(request: Request, body: ContactCorrectionBody):
    try:
        svc = _service(request)
        result = svc.correct_contact(
            body.model_dump(mode="json"),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=int(result.get("status_code", 200)))
    except PrivacyError as exc:
        return _failure(request, exc)


@router.get("/me/privacy-requests")
def get_my_privacy_requests(request: Request):
    try:
        svc = _service(request)
        payload = svc.list_requests(
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=200)
    except PrivacyError as exc:
        return _failure(request, exc)


@router.post("/me/privacy-requests")
def post_my_privacy_request(request: Request, body: CreatePrivacyRequestBody):
    try:
        svc = _service(request)
        result = svc.create_request(
            body.model_dump(mode="json"),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=int(result.get("status_code", 202)))
    except PrivacyError as exc:
        return _failure(request, exc)


@router.get("/me/privacy-requests/{request_id}")
def get_my_privacy_request(request: Request, request_id: UUID):
    try:
        svc = _service(request)
        payload = svc.get_request(
            request_id,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=200)
    except PrivacyError as exc:
        return _failure(request, exc)


@router.post("/me/privacy-requests/{request_id}/reissue")
def post_reissue_export(request: Request, request_id: UUID):
    try:
        svc = _service(request)
        result = svc.reissue_export(
            request_id,
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=int(result.get("status_code", 200)))
    except PrivacyError as exc:
        return _failure(request, exc)


@router.get("/files/{file_id}")
def get_export_file(request: Request, file_id: UUID):
    try:
        svc = _service(request)
        payload = svc.download_export(
            file_id,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=200)
    except PrivacyError as exc:
        return _failure(request, exc)


# ----------------------------------------------------------------------
# Admin ADM / AUD routes
# ----------------------------------------------------------------------

@router.get("/admin/privacy/requests")
def get_admin_privacy_requests(
    request: Request,
    status: Literal[
        "submitted", "in_review", "ready", "completed",
        "partially_completed", "deferred", "rejected", "withdrawn",
    ] | None = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
):
    try:
        svc = _service(request)
        payload = svc.admin_list_requests(
            status=status,
            limit=limit,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=200)
    except PrivacyError as exc:
        return _failure(request, exc)


@router.post("/admin/privacy/{request_id}/decision")
def post_admin_privacy_decision(request: Request, request_id: UUID, body: AdminDecisionBody):
    try:
        svc = _service(request)
        result = svc.admin_apply_decision(
            request_id,
            body.model_dump(mode="json"),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=int(result.get("status_code", 200)))
    except PrivacyError as exc:
        return _failure(request, exc)


@router.get("/admin/privacy/holds")
def get_admin_holds(
    request: Request,
    include_released: bool = Query(default=False),
):
    try:
        svc = _service(request)
        payload = svc.admin_list_holds(
            include_released=include_released,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=200)
    except PrivacyError as exc:
        return _failure(request, exc)


@router.post("/admin/privacy/holds")
def post_admin_hold(request: Request, body: CreateHoldBody):
    try:
        svc = _service(request)
        result = svc.admin_create_hold(
            body.model_dump(mode="json"),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=int(result.get("status_code", 201)))
    except PrivacyError as exc:
        return _failure(request, exc)


@router.post("/admin/privacy/holds/{hold_id}/release")
def post_admin_release_hold(request: Request, hold_id: UUID, body: ReleaseHoldBody):
    try:
        svc = _service(request)
        result = svc.admin_release_hold(
            hold_id,
            body.model_dump(mode="json"),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=int(result.get("status_code", 200)))
    except PrivacyError as exc:
        return _failure(request, exc)


@router.get("/admin/privacy/retention-rules")
def get_admin_retention_rules(request: Request):
    try:
        svc = _service(request)
        payload = svc.admin_list_retention_rules(
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=200)
    except PrivacyError as exc:
        return _failure(request, exc)


@router.post("/admin/privacy/retention-rules")
def post_admin_retention_rule(request: Request, body: CreateRetentionRuleBody):
    try:
        svc = _service(request)
        result = svc.admin_create_retention_rule(
            body.model_dump(mode="json", by_alias=True),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=int(result.get("status_code", 201)))
    except PrivacyError as exc:
        return _failure(request, exc)


@router.post("/admin/privacy/tombstones/replay")
def post_admin_replay_tombstones(request: Request, body: TombstoneReplayBody | None = None):
    try:
        svc = _service(request)
        payload_in = body.model_dump(mode="json") if body is not None else {}
        result = svc.admin_replay_tombstones(
            payload_in,
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, result, status_code=200)
    except PrivacyError as exc:
        return _failure(request, exc)


@router.get("/admin/privacy/audit")
def get_admin_privacy_audit(request: Request, limit: int = Query(default=50, ge=1, le=200)):
    try:
        svc = _service(request)
        payload = svc.admin_list_audit(
            limit=limit,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=200)
    except PrivacyError as exc:
        return _failure(request, exc)


class PrivacyAccessFilter(logging.Filter):
    """Redact privacy request IDs, file IDs, hold IDs and query tokens from uvicorn access logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            path = args[2].partition("?")[0]
            if re.fullmatch(r"/api/v1/me/privacy-requests/[^/]+(?:/reissue)?", path):
                tail = "/reissue" if path.endswith("/reissue") else ""
                record.args = (*args[:2], f"/api/v1/me/privacy-requests/{{id}}{tail}", *args[3:])
            elif re.fullmatch(r"/api/v1/files/[^/]+", path):
                record.args = (*args[:2], "/api/v1/files/{id}", *args[3:])
            elif re.fullmatch(r"/api/v1/admin/privacy/[^/]+/decision", path):
                record.args = (*args[:2], "/api/v1/admin/privacy/{id}/decision", *args[3:])
            elif re.fullmatch(r"/api/v1/admin/privacy/holds/[^/]+/release", path):
                record.args = (*args[:2], "/api/v1/admin/privacy/holds/{id}/release", *args[3:])
            elif path in {
                "/api/v1/me/consents",
                "/api/v1/me/contact-correction",
                "/api/v1/me/privacy-requests",
                "/api/v1/admin/privacy/requests",
                "/api/v1/admin/privacy/holds",
                "/api/v1/admin/privacy/retention-rules",
                "/api/v1/admin/privacy/tombstones/replay",
                "/api/v1/admin/privacy/audit",
            }:
                record.args = (*args[:2], path, *args[3:])
        return True


def redact_privacy_access_logs() -> None:
    access_log = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, PrivacyAccessFilter) for item in access_log.filters):
        access_log.addFilter(PrivacyAccessFilter())
