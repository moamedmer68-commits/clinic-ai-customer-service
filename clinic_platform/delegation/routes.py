"""Versioned PAT-03 HTTP boundary for Feature 018 (default-off)."""

from __future__ import annotations

from datetime import datetime
import logging
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from clinic_platform.delegation.service import DelegationError
from clinic_platform.identity.routes import OVERRIDE_HEADERS, _locale, _parse_if_match
from clinic_platform.identity.sessions import SESSION_COOKIE, IdentityError


favorites_router = APIRouter(prefix="/api/v1")
delegation_router = APIRouter(prefix="/api/v1")

_IDEMPOTENCY_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,128}$")

_MESSAGES = {
    "unauthorized": ("Authentication is required.", "يلزم تسجيل الدخول."),
    "forbidden": ("This action is not permitted for your account or grant.", "الإجراء ده غير مسموح به لحسابك أو للتفويض ده."),
    "mfa_required": ("Fresh two-factor verification is required for review decisions.", "يلزم التحقق الثنائي الحديث لاعتماد قرارات المراجعة."),
    "not_found": ("This record is unavailable.", "السجل ده غير متاح."),
    "conflict": ("This request conflicts with current delegation or slot state.", "الطلب ده يتعارض مع حالة التفويض أو الموعد الحالية."),
    "idempotency_mismatch": ("This request key was already used with different details.", "مفتاح الطلب ده اتستخدم قبل كده ببيانات مختلفة."),
    "terms_changed": ("Live slot or fee terms changed. Review the updated terms and confirm again.", "تفاصيل الموعد أو السعر اتغيرت. راجع البيانات الجديدة وأكّد تاني."),
    "expired": ("This delegation request has expired.", "طلب التفويض ده انتهت صلاحيته."),
    "stale_revision": ("This record changed elsewhere. Reload and try again.", "السجل اتحدث في مكان تاني. أعد التحميل وحاول تاني."),
    "validation_error": ("Check your request details and try again.", "راجع بيانات الطلب وحاول تاني."),
    "unavailable": ("Delegated access service is temporarily unavailable. Try again shortly.", "خدمة التفويض غير متاحة مؤقتاً. حاول تاني بعد شوية."),
}


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateDelegationBody(StrictBody):
    beneficiary_patient_id: UUID | None = None
    delegate_user_id: UUID | None = None
    authority: Literal["parent_guardian", "caregiver", "family_member", "power_of_attorney"]
    rights: list[Literal["view", "book", "reschedule", "cancel"]] = Field(min_length=1, max_length=4)
    evidence_file_id: UUID
    valid_from: datetime
    expires_at: datetime


class DecideDelegationBody(StrictBody):
    decision: Literal["approve", "decline"]
    reason_code: str = Field(min_length=1, max_length=120)


class DelegatedBookBody(StrictBody):
    delegation_id: UUID
    beneficiary_patient_id: UUID
    slot_id: UUID
    service_id: UUID
    expected_amount_minor: int = Field(ge=0)
    expected_policy_version: int = Field(ge=1)
    expected_starts_at: datetime
    expected_ends_at: datetime
    expected_price_version: int = Field(ge=1)
    doctor_id: UUID | None = None
    expected_slot_version: int | None = Field(default=None, ge=1)
    expected_pricing_id: UUID | None = None
    expected_currency: str | None = Field(default="EGP", min_length=3, max_length=3)
    source: Literal["online", "assisted"] = "online"


class DelegatedCancelBody(StrictBody):
    reason_code: str = Field(default="delegated_cancel", pattern=r"^[a-z][a-z0-9_]{1,63}$")
    expected_policy_version: int | None = Field(default=None, ge=1)


def _service(request: Request):
    if any(name in request.headers for name in OVERRIDE_HEADERS):
        raise DelegationError("validation_error")
    svc = getattr(request.app.state, "delegated_access", None)
    if svc is None:
        raise DelegationError("unavailable")
    return svc


def _idempotency_key(request: Request) -> str:
    key = request.headers.get("idempotency-key", "")
    if not _IDEMPOTENCY_PATTERN.fullmatch(key):
        raise DelegationError("validation_error")
    return key


def _if_match(request: Request) -> int:
    try:
        return _parse_if_match(request.headers.get("if-match"))
    except IdentityError as exc:
        raise DelegationError(exc.code) from None


def _json_response(request: Request, payload: dict, status_code: int = 200, *, etag: str | None = None) -> JSONResponse:
    locale = _locale(request.headers.get("accept-language", ""))
    response = JSONResponse(payload, status_code=status_code)
    response.headers.update({"Cache-Control": "no-store", "Content-Language": locale, "Vary": "Accept-Language"})
    if etag is not None:
        response.headers["ETag"] = etag
    return response


def _no_content_response(request: Request) -> Response:
    locale = _locale(request.headers.get("accept-language", ""))
    response = Response(status_code=204)
    response.headers.update({"Cache-Control": "no-store", "Content-Language": locale, "Vary": "Accept-Language"})
    return response


def _failure(request: Request, exc: DelegationError) -> JSONResponse:
    locale = _locale(request.headers.get("accept-language", ""))
    en_msg, ar_msg = _MESSAGES.get(exc.detail_code, _MESSAGES.get(exc.code, _MESSAGES["unavailable"]))
    code = exc.detail_code if exc.detail_code in ("idempotency_mismatch", "terms_changed", "mfa_required") else exc.code
    body: dict = {
        "error": {
            "code": code,
            "message": ar_msg if locale == "ar-EG" else en_msg,
        },
        "request_id": request.state.request_id,
    }
    if exc.current_terms is not None:
        body["current_terms"] = exc.current_terms
    return _json_response(request, body, status_code=exc.status)


# ---- P05 Self-Only Favorites Routes ----

@favorites_router.get("/me/favorites")
def get_my_favorites(request: Request):
    try:
        svc = _service(request)
        payload = svc.list_favorites(
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=200)
    except DelegationError as exc:
        return _failure(request, exc)


@favorites_router.put("/me/favorites/{doctor_id}")
def put_my_favorite(request: Request, doctor_id: UUID):
    try:
        svc = _service(request)
        payload = svc.put_favorite(
            doctor_id,
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=int(payload.get("status_code", 200)))
    except DelegationError as exc:
        return _failure(request, exc)


@favorites_router.delete("/me/favorites/{doctor_id}")
def delete_my_favorite(request: Request, doctor_id: UUID):
    try:
        svc = _service(request)
        svc.delete_favorite(
            doctor_id,
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _no_content_response(request)
    except DelegationError as exc:
        return _failure(request, exc)


# ---- P04 Delegation Lifecycle Routes ----

@delegation_router.get("/me/delegations")
def get_my_delegations(request: Request):
    try:
        svc = _service(request)
        payload = svc.list_delegations(
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=200)
    except DelegationError as exc:
        return _failure(request, exc)


@delegation_router.post("/me/delegations")
def post_my_delegation(request: Request, body: CreateDelegationBody):
    try:
        svc = _service(request)
        payload, etag = svc.create_delegation_request(
            body.model_dump(mode="json"),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=int(payload.get("status_code", 201)), etag=etag)
    except DelegationError as exc:
        return _failure(request, exc)


@delegation_router.post("/admin/delegations/{delegation_id}/decision")
def post_admin_delegation_decision(request: Request, delegation_id: UUID, body: DecideDelegationBody):
    try:
        svc = _service(request)
        payload, etag = svc.decide_delegation(
            delegation_id,
            decision=body.decision,
            reason_code=body.reason_code,
            revision=_if_match(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=200, etag=etag)
    except DelegationError as exc:
        return _failure(request, exc)


@delegation_router.delete("/me/delegations/{delegation_id}")
def delete_my_delegation(request: Request, delegation_id: UUID):
    try:
        svc = _service(request)
        svc.revoke_delegation(
            delegation_id,
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _no_content_response(request)
    except DelegationError as exc:
        return _failure(request, exc)


# ---- Delegated Booking & Visit Routes ----

@delegation_router.post("/clinics/{clinic_id}/branches/{branch_id}/delegated-appointments")
def post_delegated_appointment(request: Request, clinic_id: UUID, branch_id: UUID, body: DelegatedBookBody):
    try:
        svc = _service(request)
        payload, etag = svc.book_delegated_appointment(
            clinic_id,
            branch_id,
            body.model_dump(mode="json"),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=int(payload.get("status_code", 201)), etag=etag)
    except DelegationError as exc:
        return _failure(request, exc)


@delegation_router.get("/me/delegations/{delegation_id}/appointments")
def get_delegated_appointments(request: Request, delegation_id: UUID):
    try:
        svc = _service(request)
        payload = svc.list_delegated_appointments(
            delegation_id,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=200)
    except DelegationError as exc:
        return _failure(request, exc)


@delegation_router.get("/me/delegations/{delegation_id}/appointments/{appointment_id}")
def get_delegated_appointment(request: Request, delegation_id: UUID, appointment_id: UUID):
    try:
        svc = _service(request)
        payload, etag = svc.get_delegated_appointment(
            delegation_id,
            appointment_id,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=200, etag=etag)
    except DelegationError as exc:
        return _failure(request, exc)


@delegation_router.post("/me/delegations/{delegation_id}/appointments/{appointment_id}/cancel")
def post_cancel_delegated_appointment(
    request: Request,
    delegation_id: UUID,
    appointment_id: UUID,
    body: DelegatedCancelBody | None = None,
):
    try:
        svc = _service(request)
        payload, etag = svc.cancel_delegated_appointment(
            delegation_id,
            appointment_id,
            (body or DelegatedCancelBody()).model_dump(mode="json"),
            revision=_if_match(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, payload, status_code=200, etag=etag)
    except DelegationError as exc:
        return _failure(request, exc)


# ---- Access Log Redaction Filter ----

class DelegationAccessFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            path = args[2].partition("?")[0]
            redacted: str | None = None
            if path == "/api/v1/me/favorites":
                redacted = "/api/v1/me/favorites"
            elif re.fullmatch(r"/api/v1/me/favorites/[^/]+", path):
                redacted = "/api/v1/me/favorites/{doctor_id}"
            elif path == "/api/v1/me/delegations":
                redacted = "/api/v1/me/delegations"
            elif re.fullmatch(r"/api/v1/me/delegations/[^/]+", path):
                redacted = "/api/v1/me/delegations/{id}"
            elif re.fullmatch(r"/api/v1/me/delegations/[^/]+/appointments", path):
                redacted = "/api/v1/me/delegations/{id}/appointments"
            elif re.fullmatch(r"/api/v1/me/delegations/[^/]+/appointments/[^/]+", path):
                redacted = "/api/v1/me/delegations/{id}/appointments/{appointment_id}"
            elif re.fullmatch(r"/api/v1/me/delegations/[^/]+/appointments/[^/]+/cancel", path):
                redacted = "/api/v1/me/delegations/{id}/appointments/{appointment_id}/cancel"
            elif re.fullmatch(r"/api/v1/admin/delegations/[^/]+/decision", path):
                redacted = "/api/v1/admin/delegations/{id}/decision"
            elif re.fullmatch(r"/api/v1/clinics/[^/]+/branches/[^/]+/delegated-appointments", path):
                redacted = "/api/v1/clinics/{clinic_id}/branches/{branch_id}/delegated-appointments"
            if redacted is not None:
                record.args = (*args[:2], redacted, *args[3:])
        return True


def redact_delegation_access_logs() -> None:
    access_log = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, DelegationAccessFilter) for item in access_log.filters):
        access_log.addFilter(DelegationAccessFilter())
