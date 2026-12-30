"""Versioned AI / CAT / APT / SCH / HELP HTTP boundary for Feature 014 (default-off)."""

from __future__ import annotations

from datetime import datetime
import logging
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from clinic_platform.assistant.service import AssistantError
from clinic_platform.identity.routes import OVERRIDE_HEADERS, _locale, _parse_if_match
from clinic_platform.identity.sessions import SESSION_COOKIE, IdentityError


router = APIRouter(prefix="/api/v1")
CLINIC = "/clinics/{clinic_id}"
BRANCH = CLINIC + "/branches/{branch_id}"
_IDEMPOTENCY_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,128}$")

_MESSAGES: dict[str, tuple[str, str]] = {
    "subscription_limit": ("The clinic’s assistant allowance is unavailable. You can still book directly.",
                           "استخدام مساعد العيادة مش متاح حاليًا. تقدر تحجز مباشرة."),
    "unauthorized": ("Authentication is required.", "يلزم تسجيل الدخول."),
    "forbidden": ("You do not have permission for this receptionist operation.", "مش مسموح لك تنفذ العملية دي."),
    "self_approval_forbidden": (
        "An independent authorized reviewer must publish knowledge drafted by someone else.",
        "لازم مراجع مختلف ومصرّح له يعتمد وينشر المحتوى ده.",
    ),
    "knowledge_scan_rejected": (
        "This knowledge document failed safety scanning and cannot be published.",
        "المستند ده فشل في فحص الأمان ومش ممكن نشره.",
    ),
    "unsafe_config_content": (
        "Receptionist settings may not contain prompt instructions, secrets, or external URLs.",
        "إعدادات المساعد لا يجوز أن تحتوي على تعليمات مخفية أو مفاتيح سرية أو روابط خارجية.",
    ),
    "not_found": ("This receptionist record is unavailable.", "السجل المطلوب غير متاح."),
    "conflict": ("This request conflicts with the current state.", "الطلب ده بيتعارض مع الحالة الحالية."),
    "slot_unavailable": (
        "That appointment slot is no longer available. Review another time.",
        "الموعد ده مبقاش متاح. اختار وقت تاني للمراجعة.",
    ),
    "terms_changed": (
        "The live fee, slot, or policy changed. Review the updated details before confirming.",
        "السعر أو الموعد أو السياسة اتغيروا. راجع البيانات الجديدة قبل التأكيد.",
    ),
    "idempotency_mismatch": (
        "This request key was already used with different details.",
        "مفتاح الطلب ده اتستخدم قبل كده ببيانات مختلفة.",
    ),
    "expired": (
        "This proposal expired. Request a fresh review before confirming.",
        "انتهت صلاحية المقترح ده. اطلب مراجعة جديدة قبل التأكيد.",
    ),
    "stale_revision": (
        "This conversation or record changed elsewhere. Reload and try again.",
        "المحادثة أو السجل اتحدث في مكان تاني. حمّل من جديد وحاول تاني.",
    ),
    "handoff_persistence_failed": (
        "We could not save a human-support case right now. No case number was issued; please contact the clinic directly.",
        "تعذر حفظ طلب الدعم حالياً ولم يتم إصدار رقم حالة. يرجى التواصل مع العيادة مباشرة.",
    ),
    "validation_error": ("Check the submitted details and try again.", "راجع البيانات المدخلة وحاول تاني."),
    "unavailable": (
        "Grounded receptionist service is temporarily unavailable. Direct booking and support remain available.",
        "خدمة المساعد غير متاحة مؤقتاً. الحجز المباشر والدعم متاحان دائماً.",
    ),
}


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ReceptionistPolicyBody(StrictBody):
    greeting_ar: str | None = Field(default=None, max_length=300)
    greeting_en: str | None = Field(default=None, max_length=300)
    support_hours: str | None = Field(default=None, max_length=160)
    tone: Literal["warm_formal", "concise_neutral"] = "warm_formal"
    fallback_phone: str | None = Field(default=None, max_length=40)
    proposals_enabled: bool = True
    spend_ceiling_micros: int | None = Field(default=None, ge=0, le=1_000_000_000)


class UpdateReceptionistConfigBody(StrictBody):
    branch_id: UUID | None = None
    languages: list[Literal["ar-EG", "en-EG"]] = Field(min_length=1, max_length=2)
    policy: ReceptionistPolicyBody = Field(default_factory=ReceptionistPolicyBody)
    model_key: Literal["deterministic-only", "gemini-2.5-flash-lite", "gemini-3.5-flash-lite"] = "deterministic-only"
    handoff_target: str = Field(min_length=2, max_length=120)
    enabled: bool = False


class PreviewBody(StrictBody):
    query: str = Field(min_length=1, max_length=500)
    locale: Literal["ar-EG", "en-EG"] = "ar-EG"
    branch_id: UUID | None = None


class DraftKnowledgeBody(StrictBody):
    source_key: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]{1,63}$")
    title: str = Field(min_length=3, max_length=160)
    locale: Literal["ar-EG", "en-EG"] = "ar-EG"
    content: str = Field(min_length=10, max_length=8000)
    branch_id: UUID | None = None
    audience: Literal["patient", "public"] = "patient"
    valid_from: datetime | None = None
    expires_at: datetime | None = None
    file_id: UUID | None = None


class PublishKnowledgeBody(StrictBody):
    review_note: str = Field(min_length=3, max_length=300)


class WithdrawKnowledgeBody(StrictBody):
    reason: str = Field(min_length=3, max_length=300)


class CreateConversationBody(StrictBody):
    branch_id: UUID | None = None
    locale: Literal["ar-EG", "en-EG"] = "ar-EG"
    title: str | None = Field(default=None, max_length=160)


class SendMessageBody(StrictBody):
    body: str = Field(min_length=1, max_length=1500)
    client_ref: str = Field(pattern=r"^[A-Za-z0-9._:-]{1,64}$")
    locale: Literal["ar-EG", "en-EG"] | None = None
    branch_id: UUID | None = None
    selected_doctor_id: UUID | None = None
    selected_slot_id: UUID | None = None
    selected_appointment_id: UUID | None = None
    sort_preference: Literal["relevance", "price", "earliest"] | None = None
    bound_action_id: UUID | None = None


class DecideActionBody(StrictBody):
    decision: Literal["confirm", "decline"]
    conversation_version: int = Field(ge=1)


class RequestHandoffBody(StrictBody):
    summary: str = Field(min_length=3, max_length=500)
    branch_id: UUID | None = None
    trigger: Literal["human_requested", "complaint_requested", "urgent_safety", "unresolved_question"] = "human_requested"


class AckHandoffBody(StrictBody):
    status: Literal["acknowledged", "resolved"] = "acknowledged"
    note: str | None = Field(default=None, max_length=1000)


def _service(request: Request):
    if any(name in request.headers for name in OVERRIDE_HEADERS):
        raise AssistantError("validation_error")
    svc = getattr(request.app.state, "grounded_reception", None)
    if svc is None:
        raise AssistantError("unavailable")
    return svc


def _idempotency_key(request: Request) -> str:
    key = request.headers.get("idempotency-key", "")
    if not _IDEMPOTENCY_PATTERN.fullmatch(key):
        raise AssistantError("validation_error")
    return key


def _if_match(request: Request) -> int:
    try:
        return _parse_if_match(request.headers.get("if-match"))
    except IdentityError as exc:
        raise AssistantError(exc.code) from None


def _optional_if_match(request: Request) -> int | None:
    raw = request.headers.get("if-match")
    if not raw:
        return None
    return _if_match(request)


def _json_response(request: Request, payload: dict, status_code: int = 200, etag: int | None = None) -> JSONResponse:
    locale = _locale(request.headers.get("accept-language", ""))
    response = JSONResponse(payload, status_code=status_code)
    response.headers.update({"Cache-Control": "no-store", "Content-Language": locale, "Vary": "Accept-Language"})
    if etag is not None:
        response.headers["ETag"] = f'"{etag}"'
    return response


def _failure(request: Request, exc: AssistantError) -> JSONResponse:
    locale = _locale(request.headers.get("accept-language", ""))
    ar = locale == "ar-EG"
    en_msg, ar_msg = _MESSAGES.get(exc.detail_code, _MESSAGES.get(exc.code, _MESSAGES["unavailable"]))
    body: dict = {
        "error": {
            "code": exc.detail_code,
            "message": ar_msg if ar else en_msg,
        },
        "request_id": request.state.request_id,
    }
    if exc.findings is not None:
        body["findings"] = exc.findings
    if exc.current_terms is not None:
        body["current_terms"] = exc.current_terms
    if exc.fallback_contact is not None:
        body["fallback_contact"] = exc.fallback_contact
    return _json_response(request, body, status_code=exc.status)


# ----------------------------------------------------------------------
# C07 Receptionist settings & private preview
# ----------------------------------------------------------------------

@router.get(CLINIC + "/receptionist")
def get_receptionist_config(request: Request, clinic_id: UUID, branch_id: UUID | None = Query(default=None)):
    try:
        res = _service(request).get_config(
            clinic_id,
            branch_id=branch_id,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        etag = int(res["active"]["revision"]) if res.get("active") else None
        return _json_response(request, res, status_code=200, etag=etag)
    except AssistantError as exc:
        return _failure(request, exc)


@router.put(CLINIC + "/receptionist")
def put_receptionist_config(request: Request, clinic_id: UUID, body: UpdateReceptionistConfigBody):
    try:
        res = _service(request).update_config(
            clinic_id,
            body.model_dump(mode="json"),
            expected_revision=_optional_if_match(request),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, res, status_code=200, etag=int(res["config"]["revision"]))
    except AssistantError as exc:
        return _failure(request, exc)


@router.post(CLINIC + "/receptionist/preview")
def post_receptionist_preview(request: Request, clinic_id: UUID, body: PreviewBody):
    try:
        res = _service(request).preview_reply(
            clinic_id,
            body.model_dump(mode="json"),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, res, status_code=200)
    except AssistantError as exc:
        return _failure(request, exc)


# ----------------------------------------------------------------------
# C08 Clinic knowledge governance
# ----------------------------------------------------------------------

@router.get(CLINIC + "/knowledge")
def list_knowledge(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID | None = Query(default=None),
    status: Literal["draft", "published", "withdrawn", "rejected"] | None = Query(default=None),
    locale: Literal["ar-EG", "en-EG"] | None = Query(default=None),
):
    try:
        res = _service(request).list_knowledge(
            clinic_id,
            branch_id=branch_id,
            status=status,
            locale=locale,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, res, status_code=200)
    except AssistantError as exc:
        return _failure(request, exc)


@router.post(CLINIC + "/knowledge")
def draft_knowledge(request: Request, clinic_id: UUID, body: DraftKnowledgeBody):
    try:
        res = _service(request).draft_knowledge(
            clinic_id,
            body.model_dump(mode="json"),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, res, status_code=201, etag=int(res["document"]["version"]))
    except AssistantError as exc:
        return _failure(request, exc)


@router.post(CLINIC + "/knowledge/{document_id}/publish")
def publish_knowledge(request: Request, clinic_id: UUID, document_id: UUID, body: PublishKnowledgeBody):
    try:
        res = _service(request).publish_knowledge(
            clinic_id,
            document_id,
            body.model_dump(mode="json"),
            expected_version=_if_match(request),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, res, status_code=200, etag=int(res["document"]["version"]))
    except AssistantError as exc:
        return _failure(request, exc)


@router.post(CLINIC + "/knowledge/{document_id}/withdraw")
def withdraw_knowledge(request: Request, clinic_id: UUID, document_id: UUID, body: WithdrawKnowledgeBody):
    try:
        res = _service(request).withdraw_knowledge(
            clinic_id,
            document_id,
            body.model_dump(mode="json"),
            expected_version=_if_match(request),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, res, status_code=200, etag=int(res["document"]["version"]))
    except AssistantError as exc:
        return _failure(request, exc)


# ----------------------------------------------------------------------
# P09 / P10 Scoped patient conversations, turns, bound decisions & handoffs
# ----------------------------------------------------------------------

@router.get("/me/conversations")
def list_my_conversations(
    request: Request,
    clinic_id: UUID | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=50),
):
    try:
        res = _service(request).list_conversations(
            clinic_id=clinic_id,
            limit=limit,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, res, status_code=200)
    except AssistantError as exc:
        return _failure(request, exc)


@router.get(CLINIC + "/conversations")
def list_clinic_conversations(request: Request, clinic_id: UUID, limit: int = Query(default=25, ge=1, le=50)):
    try:
        res = _service(request).list_conversations(
            clinic_id=clinic_id,
            limit=limit,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, res, status_code=200)
    except AssistantError as exc:
        return _failure(request, exc)


@router.post(CLINIC + "/conversations")
def create_conversation(request: Request, clinic_id: UUID, body: CreateConversationBody | None = None):
    try:
        payload = body.model_dump(mode="json") if body is not None else {}
        res = _service(request).create_conversation(
            clinic_id,
            payload,
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, res, status_code=201, etag=int(res["conversation"]["version"]))
    except AssistantError as exc:
        return _failure(request, exc)


@router.get(CLINIC + "/conversations/{conversation_id}")
def get_conversation(request: Request, clinic_id: UUID, conversation_id: UUID):
    try:
        res = _service(request).get_conversation(
            clinic_id,
            conversation_id,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, res, status_code=200, etag=int(res["conversation"]["version"]))
    except AssistantError as exc:
        return _failure(request, exc)


@router.delete(CLINIC + "/conversations/{conversation_id}")
def delete_conversation(request: Request, clinic_id: UUID, conversation_id: UUID):
    try:
        _service(request).delete_conversation(
            clinic_id,
            conversation_id,
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        locale = _locale(request.headers.get("accept-language", ""))
        resp = Response(status_code=204)
        resp.headers.update({"Cache-Control": "no-store", "Content-Language": locale, "Vary": "Accept-Language"})
        return resp
    except AssistantError as exc:
        return _failure(request, exc)


@router.post(CLINIC + "/conversations/{conversation_id}/messages")
def send_conversation_message(
    request: Request, clinic_id: UUID, conversation_id: UUID, body: SendMessageBody
):
    try:
        res = _service(request).send_message(
            clinic_id,
            conversation_id,
            body.model_dump(mode="json"),
            expected_version=_if_match(request),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        ver = int((res.get("conversation") or {}).get("version") or 1)
        return _json_response(request, res, status_code=200, etag=ver)
    except AssistantError as exc:
        return _failure(request, exc)


@router.post(BRANCH + "/actions/{action_id}/decision")
def decide_pending_action(
    request: Request, clinic_id: UUID, branch_id: UUID, action_id: UUID, body: DecideActionBody
):
    try:
        res = _service(request).decide_pending_action(
            clinic_id,
            branch_id,
            action_id,
            body.model_dump(mode="json"),
            expected_version=_if_match(request),
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, res, status_code=200)
    except AssistantError as exc:
        return _failure(request, exc)


@router.post(CLINIC + "/conversations/{conversation_id}/handoff")
def request_handoff(request: Request, clinic_id: UUID, conversation_id: UUID, body: RequestHandoffBody):
    try:
        locale = _locale(request.headers.get("accept-language", ""))
        res = _service(request).request_handoff(
            clinic_id,
            conversation_id,
            body.model_dump(mode="json"),
            locale=locale,
            idempotency_key=_idempotency_key(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, res, status_code=201)
    except AssistantError as exc:
        return _failure(request, exc)


# ----------------------------------------------------------------------
# R05 Staff handoff queue
# ----------------------------------------------------------------------

@router.get(CLINIC + "/handoffs")
def list_clinic_handoffs(
    request: Request,
    clinic_id: UUID,
    branch_id: UUID | None = Query(default=None),
    status: Literal["pending", "acknowledged", "resolved", "cancelled"] | None = Query(default=None),
):
    try:
        res = _service(request).list_handoffs(
            clinic_id,
            branch_id=branch_id,
            status=status,
            raw_token=request.cookies.get(SESSION_COOKIE),
            request_id=request.state.request_id,
        )
        return _json_response(request, res, status_code=200)
    except AssistantError as exc:
        return _failure(request, exc)


@router.post(CLINIC + "/handoffs/{ticket_id}/acknowledge")
def acknowledge_clinic_handoff(request: Request, clinic_id: UUID, ticket_id: UUID, body: AckHandoffBody):
    try:
        res = _service(request).acknowledge_handoff(
            clinic_id,
            ticket_id,
            body.model_dump(mode="json"),
            expected_version=_if_match(request),
            raw_token=request.cookies.get(SESSION_COOKIE),
            csrf=request.headers.get("x-csrf-token"),
            origin=request.headers.get("origin"),
            request_id=request.state.request_id,
        )
        return _json_response(request, res, status_code=200, etag=int(res["ticket"]["version"]))
    except AssistantError as exc:
        return _failure(request, exc)


# ----------------------------------------------------------------------
# Access-log redaction filter
# ----------------------------------------------------------------------

_REDACT_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"/api/v1/clinics/[^/?]+/branches/[^/?]+/actions/[^/?]+/decision(?:\?.*)?$"), "/api/v1/clinics/{id}/branches/{id}/actions/{id}/decision"),
    (re.compile(r"/api/v1/clinics/[^/?]+/conversations/[^/?]+/messages(?:\?.*)?$"), "/api/v1/clinics/{id}/conversations/{id}/messages"),
    (re.compile(r"/api/v1/clinics/[^/?]+/conversations/[^/?]+/handoff(?:\?.*)?$"), "/api/v1/clinics/{id}/conversations/{id}/handoff"),
    (re.compile(r"/api/v1/clinics/[^/?]+/conversations/[^/?]+(?:\?.*)?$"), "/api/v1/clinics/{id}/conversations/{id}"),
    (re.compile(r"/api/v1/clinics/[^/?]+/conversations(?:\?.*)?$"), "/api/v1/clinics/{id}/conversations"),
    (re.compile(r"/api/v1/clinics/[^/?]+/knowledge/[^/?]+/(publish|withdraw)(?:\?.*)?$"), r"/api/v1/clinics/{id}/knowledge/{id}/\1"),
    (re.compile(r"/api/v1/clinics/[^/?]+/knowledge(?:\?.*)?$"), "/api/v1/clinics/{id}/knowledge"),
    (re.compile(r"/api/v1/clinics/[^/?]+/receptionist/preview(?:\?.*)?$"), "/api/v1/clinics/{id}/receptionist/preview"),
    (re.compile(r"/api/v1/clinics/[^/?]+/receptionist(?:\?.*)?$"), "/api/v1/clinics/{id}/receptionist"),
    (re.compile(r"/api/v1/clinics/[^/?]+/handoffs/[^/?]+/acknowledge(?:\?.*)?$"), "/api/v1/clinics/{id}/handoffs/{id}/acknowledge"),
    (re.compile(r"/api/v1/clinics/[^/?]+/handoffs(?:\?.*)?$"), "/api/v1/clinics/{id}/handoffs"),
    (re.compile(r"/api/v1/me/conversations(?:\?.*)?$"), "/api/v1/me/conversations"),
)


class AssistantAccessFilter(logging.Filter):
    """Redact clinic, branch, conversation, action, document IDs and query strings from uvicorn.access."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) >= 3 and isinstance(record.args[2], str):
            raw = record.args[2]
            for pattern, replacement in _REDACT_PATTERNS:
                if pattern.match(raw):
                    updated = list(record.args)
                    updated[2] = pattern.sub(replacement, raw)
                    record.args = tuple(updated)
                    break
        return True


def redact_assistant_access_logs() -> None:
    access_logger = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, AssistantAccessFilter) for f in access_logger.filters):
        access_logger.addFilter(AssistantAccessFilter())
