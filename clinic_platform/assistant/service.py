"""Transactional PostgreSQL 16 service for Feature 014 (AI-01 + AI-02 Ground clinic reception)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import logging
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from clinic_platform.assistant.corpus import (
    chunk_document,
    content_checksum,
    scan_knowledge_content,
    validate_safe_config_policy,
)
from clinic_platform.assistant.extractor import GeminiExtractorAdapter, UsageEvent
from clinic_platform.assistant.orchestrator import GroundedReceptionOrchestrator
from clinic_platform.booking.service import BookingError, BookingService, canonical_digest, sha256_hex
from clinic_platform.directory.verification import ClinicDirectoryService
from clinic_platform.identity.sessions import (
    ERRORS,
    IdentityError,
    bind_session_token,
    resolve_session,
    verify_csrf_and_origin,
)

logger = logging.getLogger(__name__)


class AssistantError(Exception):
    def __init__(
        self,
        code: str,
        *,
        detail_code: str | None = None,
        findings: list[dict[str, Any]] | None = None,
        current_terms: dict[str, Any] | None = None,
        fallback_contact: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(detail_code or code)
        self.code = code
        self.detail_code = detail_code or code
        self.status = 410 if code == "expired" else ERRORS.get(code, 503)
        self.findings = findings
        self.current_terms = current_terms
        self.fallback_contact = fallback_contact


_CUSTOM_DB_ERRORS: tuple[tuple[str, str, str], ...] = (
    ("idempotency_mismatch", "conflict", "idempotency_mismatch"),
    ("self_approval_forbidden", "forbidden", "self_approval_forbidden"),
    ("expired", "expired", "expired"),
)


def _map_db_error(exc: SQLAlchemyError) -> AssistantError:
    raw = str(getattr(exc, "orig", exc))
    for needle, code, detail in _CUSTOM_DB_ERRORS:
        if needle in raw:
            return AssistantError(code, detail_code=detail)
    code = ClinicDirectoryService._safe_database_error(exc)
    return AssistantError(code)


@dataclass
class AssistantService:
    engine: Engine
    trusted_origins: frozenset[str]
    booking_service: BookingService | None = None
    support_service: Any | None = None
    extractor: GeminiExtractorAdapter = field(default_factory=GeminiExtractorAdapter)
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc)
    handoff_fault_injector: Callable[[], None] | None = None
    subscription_metering: bool = False

    def __post_init__(self) -> None:
        self.orchestrator = GroundedReceptionOrchestrator(self.extractor)

    def _deny(
        self, action: str, resource_type: str, reason: str, raw_token: str | None, request_id: str
    ) -> None:
        try:
            with self.engine.begin() as db:
                if raw_token and len(raw_token) <= 256:
                    bind_session_token(db, raw_token, expected_audience=None)
                db.execute(
                    text("SELECT assistant_record_denial(:action, :resource, :reason, :req)"),
                    {"action": action, "resource": resource_type, "reason": reason, "req": request_id},
                )
        except SQLAlchemyError:
            logger.warning("Assistant audit unavailable", extra={"request_id": request_id})

    def _authenticate(
        self,
        db,
        *,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        write: bool,
        expected_audience: str | None = None,
    ):
        session = resolve_session(db, raw_token, expected_audience=None, touch=False)
        if session is None:
            raise AssistantError("unauthorized")
        if expected_audience is not None and session.audience != expected_audience:
            raise AssistantError("forbidden")
        if write:
            try:
                verify_csrf_and_origin(session, csrf, origin, self.trusted_origins)
            except IdentityError as exc:
                raise AssistantError(exc.code) from None
        return session

    def _touch(self, db) -> None:
        if not db.scalar(text("SELECT identity_touch_session()")):
            raise AssistantError("unauthorized")

    def _record_usage_events(self, clinic_id: UUID, events: list[UsageEvent]) -> None:
        if not events:
            return
        try:
            with self.engine.begin() as db:
                for ev in events:
                    db.execute(
                        text("SELECT assistant_record_usage(:clinic, CAST(:body AS jsonb))"),
                        {"clinic": clinic_id, "body": json.dumps(ev.to_dict())},
                    )
        except SQLAlchemyError:
            logger.warning("Failed to persist ai_usage metering event")

    # ------------------------------------------------------------------
    # C07 Receptionist configuration & private preview
    # ------------------------------------------------------------------

    def get_config(
        self, clinic_id: UUID, *, branch_id: UUID | None, raw_token: str | None, request_id: str
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=None, origin=None, write=False, expected_audience="staff")
                result = db.scalar(
                    text("SELECT assistant_get_config(:clinic, :branch, :req)"),
                    {"clinic": clinic_id, "branch": branch_id, "req": request_id},
                )
                self._touch(db)
                return result
        except AssistantError as exc:
            self._deny("assistant_config_read", "receptionist_config", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("assistant_config_read", "receptionist_config", mapped.code, raw_token, request_id)
            raise mapped from None

    def update_config(
        self,
        clinic_id: UUID,
        payload: dict[str, Any],
        *,
        expected_revision: int | None,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        policy = dict(payload.get("policy") or {})
        handoff_target = str(payload.get("handoff_target") or "")
        unsafe = validate_safe_config_policy(policy, handoff_target)
        if unsafe:
            self._deny("assistant_config_update", "receptionist_config", "validation_error", raw_token, request_id)
            raise AssistantError(
                "validation_error",
                detail_code="unsafe_config_content",
                findings=[{"code": code, "severity": "blocking"} for code in unsafe],
            )

        enriched = {
            **payload,
            "policy": policy,
            "expected_revision": expected_revision,
            "key_digest": sha256_hex(idempotency_key),
            "request_digest": canonical_digest({
                "op": "assistant_config_update",
                "clinic_id": str(clinic_id),
                "expected_revision": expected_revision,
                "body": payload,
            }),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True, expected_audience="staff")
                result = db.scalar(
                    text("SELECT assistant_upsert_config(:clinic, CAST(:body AS jsonb), :req)"),
                    {"clinic": clinic_id, "body": json.dumps(enriched, default=str), "req": request_id},
                )
                self._touch(db)
                return result
        except AssistantError as exc:
            self._deny("assistant_config_update", "receptionist_config", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("assistant_config_update", "receptionist_config", mapped.code, raw_token, request_id)
            raise mapped from None

    def preview_reply(
        self,
        clinic_id: UUID,
        payload: dict[str, Any],
        *,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        branch_id = UUID(str(payload["branch_id"])) if payload.get("branch_id") else None
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True, expected_audience="staff")
                ctx = db.scalar(
                    text("SELECT assistant_clinic_context(:clinic, :branch, NULL, :req)"),
                    {"clinic": clinic_id, "branch": branch_id, "req": request_id},
                )
                budget = db.scalar(text("SELECT assistant_check_budget(:clinic)"), {"clinic": clinic_id})
                self._touch(db)

            def _search(br: str | None, loc: str | None, q: str) -> list[dict[str, Any]]:
                with self.engine.begin() as db:
                    self._authenticate(db, raw_token=raw_token, csrf=None, origin=None, write=False, expected_audience="staff")
                    res = db.scalar(
                        text("SELECT assistant_search_chunks(:clinic, :branch, :locale, 'patient', :q, 20)"),
                        {"clinic": clinic_id, "branch": UUID(br) if br else None, "locale": loc, "q": q},
                    )
                    return list((res or {}).get("items") or [])

            out = self.orchestrator.run_turn({
                "user_text": str(payload["query"]),
                "locale": str(payload.get("locale") or "ar-EG"),
                "explicit_locale": payload.get("locale"),
                "now_utc": self.clock(),
                "request_id": request_id,
                "context": ctx,
                "selected_branch_id": str(branch_id) if branch_id else None,
                "within_budget": bool((budget or {}).get("within_budget", True)),
                "search_chunks_fn": _search,
            })
            self._record_usage_events(clinic_id, list(out.get("usage_events") or []))
            return {
                "preview": True,
                "intent": out.get("intent"),
                "locale": out.get("locale"),
                "reply": out.get("assistant_body") or "",
                "citations": out.get("citations") or [],
                "candidates": out.get("candidates") or [],
                "fallback_contact": ctx.get("fallback_contact"),
            }
        except AssistantError as exc:
            self._deny("assistant_config_read", "receptionist_config", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("assistant_config_read", "receptionist_config", mapped.code, raw_token, request_id)
            raise mapped from None

    # ------------------------------------------------------------------
    # C08 Knowledge governance (draft, scan, independent publish, withdraw)
    # ------------------------------------------------------------------

    def list_knowledge(
        self,
        clinic_id: UUID,
        *,
        branch_id: UUID | None,
        status: str | None,
        locale: str | None,
        raw_token: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=None, origin=None, write=False, expected_audience="staff")
                result = db.scalar(
                    text("SELECT assistant_list_knowledge(:clinic, :branch, :status, :locale, :req)"),
                    {"clinic": clinic_id, "branch": branch_id, "status": status, "locale": locale, "req": request_id},
                )
                self._touch(db)
                return result
        except AssistantError as exc:
            self._deny("assistant_kb_draft", "knowledge_document", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("assistant_kb_draft", "knowledge_document", mapped.code, raw_token, request_id)
            raise mapped from None

    def draft_knowledge(
        self,
        clinic_id: UUID,
        payload: dict[str, Any],
        *,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        title = str(payload["title"]).strip()
        content = str(payload["content"]).strip()
        checksum = content_checksum(title, content)
        branch_str = str(payload["branch_id"]) if payload.get("branch_id") else None
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True, expected_audience="staff")
                existing = db.scalar(
                    text("SELECT assistant_list_knowledge(:clinic, NULL, 'published', :locale, :req)"),
                    {"clinic": clinic_id, "locale": payload.get("locale"), "req": request_id},
                )
                findings = scan_knowledge_content(
                    title,
                    content,
                    existing_published=(existing or {}).get("documents") or (),
                    source_key=str(payload["source_key"]),
                    branch_id=branch_str,
                )
                body = {
                    **payload,
                    "title": title,
                    "content": content,
                    "checksum": checksum,
                    "status": "draft",
                    "scan_findings": [f.to_dict() for f in findings],
                }
                result = db.scalar(
                    text("SELECT assistant_draft_knowledge(:clinic, CAST(:body AS jsonb), :req)"),
                    {"clinic": clinic_id, "body": json.dumps(body, default=str), "req": request_id},
                )
                self._touch(db)
                return result
        except AssistantError as exc:
            self._deny("assistant_kb_draft", "knowledge_document", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("assistant_kb_draft", "knowledge_document", mapped.code, raw_token, request_id)
            raise mapped from None

    def publish_knowledge(
        self,
        clinic_id: UUID,
        document_id: UUID,
        payload: dict[str, Any],
        *,
        expected_version: int,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True, expected_audience="staff")
                listing = db.scalar(
                    text("SELECT assistant_list_knowledge(:clinic, NULL, NULL, NULL, :req)"),
                    {"clinic": clinic_id, "req": request_id},
                )
                docs = list((listing or {}).get("documents") or [])
                target = next((d for d in docs if str(d["id"]) == str(document_id)), None)
                if target is None:
                    raise AssistantError("not_found")
                if not listing.get("can_publish"):
                    raise AssistantError("forbidden")
                if str(target["drafted_by"]) == str(listing.get("actor_id")):
                    raise AssistantError("forbidden", detail_code="self_approval_forbidden")

                published_docs = [d for d in docs if d["status"] == "published" and d["locale"] == target["locale"]]
                findings = scan_knowledge_content(
                    target["title"],
                    target["content"],
                    existing_published=published_docs,
                    source_key=target["source_key"],
                    branch_id=target.get("branch_id"),
                )
                if findings:
                    raise AssistantError(
                        "validation_error",
                        detail_code="knowledge_scan_rejected",
                        findings=[f.to_dict() for f in findings],
                    )

                chunks = chunk_document(target["title"], target["content"])
                enriched = {
                    **payload,
                    "expected_version": expected_version,
                    "key_digest": sha256_hex(idempotency_key),
                    "request_digest": canonical_digest({
                        "op": "assistant_kb_publish",
                        "clinic_id": str(clinic_id),
                        "document_id": str(document_id),
                        "expected_version": expected_version,
                        "body": payload,
                    }),
                }
                result = db.scalar(
                    text(
                        "SELECT assistant_publish_knowledge("
                        ":clinic, :doc, CAST(:body AS jsonb), CAST(:chunks AS jsonb), :req)"
                    ),
                    {
                        "clinic": clinic_id,
                        "doc": document_id,
                        "body": json.dumps(enriched, default=str),
                        "chunks": json.dumps(chunks),
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except AssistantError as exc:
            self._deny("assistant_kb_publish", "knowledge_document", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("assistant_kb_publish", "knowledge_document", mapped.code, raw_token, request_id)
            raise mapped from None

    def withdraw_knowledge(
        self,
        clinic_id: UUID,
        document_id: UUID,
        payload: dict[str, Any],
        *,
        expected_version: int,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        enriched = {
            **payload,
            "expected_version": expected_version,
            "key_digest": sha256_hex(idempotency_key),
            "request_digest": canonical_digest({
                "op": "assistant_kb_withdraw",
                "clinic_id": str(clinic_id),
                "document_id": str(document_id),
                "expected_version": expected_version,
                "body": payload,
            }),
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True, expected_audience="staff")
                result = db.scalar(
                    text("SELECT assistant_withdraw_knowledge(:clinic, :doc, CAST(:body AS jsonb), :req)"),
                    {"clinic": clinic_id, "doc": document_id, "body": json.dumps(enriched, default=str), "req": request_id},
                )
                self._touch(db)
                return result
        except AssistantError as exc:
            self._deny("assistant_kb_withdraw", "knowledge_document", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("assistant_kb_withdraw", "knowledge_document", mapped.code, raw_token, request_id)
            raise mapped from None

    # ------------------------------------------------------------------
    # P09 / P10 Scoped patient conversations & turns
    # ------------------------------------------------------------------

    def list_conversations(
        self, *, clinic_id: UUID | None, limit: int, raw_token: str | None, request_id: str
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=None, origin=None, write=False, expected_audience="patient")
                result = db.scalar(
                    text("SELECT assistant_list_conversations(:clinic, :limit, :req)"),
                    {"clinic": clinic_id, "limit": limit, "req": request_id},
                )
                self._touch(db)
                return result
        except AssistantError as exc:
            self._deny("assistant_conversation_create", "conversation", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("assistant_conversation_create", "conversation", mapped.code, raw_token, request_id)
            raise mapped from None

    def create_conversation(
        self,
        clinic_id: UUID,
        payload: dict[str, Any],
        *,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True, expected_audience="patient")
                if self.subscription_metering:
                    db.execute(text("SET LOCAL caredesk.subscription_metering = 'on'"))
                result = db.scalar(
                    text("SELECT assistant_create_conversation(:clinic, CAST(:body AS jsonb), :req)"),
                    {"clinic": clinic_id, "body": json.dumps(payload, default=str), "req": request_id},
                )
                self._touch(db)
                return result
        except AssistantError as exc:
            self._deny("assistant_conversation_create", "conversation", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("assistant_conversation_create", "conversation", mapped.code, raw_token, request_id)
            raise mapped from None

    def get_conversation(
        self, clinic_id: UUID, conversation_id: UUID, *, raw_token: str | None, request_id: str
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=None, origin=None, write=False, expected_audience="patient")
                result = db.scalar(
                    text("SELECT assistant_get_conversation(:clinic, :conv, :req)"),
                    {"clinic": clinic_id, "conv": conversation_id, "req": request_id},
                )
                self._touch(db)
                return result
        except AssistantError as exc:
            self._deny("assistant_conversation_create", "conversation", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("assistant_conversation_create", "conversation", mapped.code, raw_token, request_id)
            raise mapped from None

    def delete_conversation(
        self,
        clinic_id: UUID,
        conversation_id: UUID,
        *,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True, expected_audience="patient")
                result = db.scalar(
                    text("SELECT assistant_delete_conversation(:clinic, :conv, :req)"),
                    {"clinic": clinic_id, "conv": conversation_id, "req": request_id},
                )
                self._touch(db)
                return result
        except AssistantError as exc:
            self._deny("assistant_conversation_delete", "conversation", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("assistant_conversation_delete", "conversation", mapped.code, raw_token, request_id)
            raise mapped from None

    def send_message(
        self,
        clinic_id: UUID,
        conversation_id: UUID,
        payload: dict[str, Any],
        *,
        expected_version: int,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        branch_id = UUID(str(payload["branch_id"])) if payload.get("branch_id") else None
        key_digest = sha256_hex(idempotency_key)
        req_digest = canonical_digest({
            "op": "assistant_message",
            "clinic_id": str(clinic_id),
            "conversation_id": str(conversation_id),
            "expected_version": expected_version,
            "body": payload,
        })
        try:
            # Phase 1: Short DB read transaction to load context & check idempotency/version BEFORE any optional LLM I/O!
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True, expected_audience="patient")
                ctx = db.scalar(
                    text("SELECT assistant_clinic_context(:clinic, :branch, :conv, :req)"),
                    {"clinic": clinic_id, "branch": branch_id, "conv": conversation_id, "req": request_id},
                )
                budget = db.scalar(text("SELECT assistant_check_budget(:clinic)"), {"clinic": clinic_id})
                self._touch(db)

            conv = ctx.get("conversation") or {}
            if int(conv.get("version") or 0) != expected_version:
                # Let commit handle idempotency replay if this key was already committed; else stale_revision
                with self.engine.begin() as db:
                    self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True, expected_audience="patient")
                    replay = db.scalar(
                        text("SELECT assistant_commit_turn(:clinic, :conv, CAST(:body AS jsonb), :req)"),
                        {
                            "clinic": clinic_id,
                            "conv": conversation_id,
                            "body": json.dumps({
                                "expected_version": expected_version,
                                "key_digest": key_digest,
                                "request_digest": req_digest,
                                "user_body": payload["body"],
                                "assistant_body": "",
                            }),
                            "req": request_id,
                        },
                    )
                    self._touch(db)
                    return replay

            def _search(br: str | None, loc: str | None, q: str) -> list[dict[str, Any]]:
                with self.engine.begin() as db:
                    self._authenticate(db, raw_token=raw_token, csrf=None, origin=None, write=False, expected_audience="patient")
                    res = db.scalar(
                        text("SELECT assistant_search_chunks(:clinic, :branch, :locale, 'patient', :q, 20)"),
                        {"clinic": clinic_id, "branch": UUID(br) if br else None, "locale": loc, "q": q},
                    )
                    return list((res or {}).get("items") or [])

            # Phase 2: Execute deterministic LangGraph supervisor outside DB lock!
            out = self.orchestrator.run_turn({
                "user_text": str(payload["body"]),
                "locale": conv.get("locale") or payload.get("locale") or "ar-EG",
                "explicit_locale": payload.get("locale"),
                "now_utc": self.clock(),
                "request_id": request_id,
                "context": ctx,
                "selected_branch_id": str(branch_id) if branch_id else None,
                "selected_doctor_id": str(payload["selected_doctor_id"]) if payload.get("selected_doctor_id") else None,
                "selected_slot_id": str(payload["selected_slot_id"]) if payload.get("selected_slot_id") else None,
                "selected_appointment_id": str(payload["selected_appointment_id"]) if payload.get("selected_appointment_id") else None,
                "sort_preference": payload.get("sort_preference"),
                "bound_action_id": str(payload["bound_action_id"]) if payload.get("bound_action_id") else None,
                "within_budget": bool((budget or {}).get("within_budget", True)),
                "search_chunks_fn": _search,
            })
            self._record_usage_events(clinic_id, list(out.get("usage_events") or []))

            # Special route 1: Bound exact affirmative/negative decision on active pending action
            if out.get("trigger_decision") in ("confirm", "decline") and ctx.get("pending_action"):
                pending = ctx["pending_action"]
                decision_res = self.decide_pending_action(
                    clinic_id,
                    UUID(str(pending["branch_id"])),
                    UUID(str(pending["id"])),
                    {
                        "decision": out["trigger_decision"],
                        "conversation_version": int(pending["conversation_version"]),
                    },
                    expected_version=int(pending["expected_version"]),
                    idempotency_key=f"msgdec-{idempotency_key}"[:128],
                    raw_token=raw_token,
                    csrf=csrf,
                    origin=origin,
                    request_id=request_id,
                )
                return {
                    "conversation": {"id": str(conversation_id), "version": decision_res["conversation_version"], "clinic_id": str(clinic_id)},
                    "assistant_message": {"role": "assistant", "body": decision_res.get("message", "")},
                    "decision_result": decision_res,
                    "pending_action": None,
                    "intent": out["trigger_decision"],
                    "citations": [],
                    "candidates": [],
                    "fallback_contact": ctx.get("fallback_contact"),
                    "replayed": bool(decision_res.get("replayed")),
                }

            # Special route 2: Explicit staff handoff trigger -> create durable ticket ONLY after persistence succeeds!
            if out.get("trigger_handoff"):
                handoff_res = self.request_handoff(
                    clinic_id,
                    conversation_id,
                    {
                        "summary": str(payload["body"])[:500],
                        "branch_id": str(branch_id) if branch_id else conv.get("branch_id"),
                        "trigger": out.get("handoff_trigger") or "human_requested",
                    },
                    locale=out.get("locale") or "ar-EG",
                    idempotency_key=f"msghnd-{idempotency_key}"[:128],
                    raw_token=raw_token,
                    csrf=csrf,
                    origin=origin,
                    request_id=request_id,
                )
                return {
                    "conversation": {"id": str(conversation_id), "version": handoff_res["conversation_version"], "clinic_id": str(clinic_id), "status": "handed_off"},
                    "assistant_message": {"role": "assistant", "body": handoff_res["message"]},
                    "handoff": handoff_res,
                    "pending_action": None,
                    "intent": "human",
                    "citations": [],
                    "candidates": [],
                    "fallback_contact": handoff_res.get("fallback_contact"),
                    "replayed": bool(handoff_res.get("replayed")),
                }

            # Phase 3: Recheck version/authority and commit messages + optional server-staged proposal atomically!
            commit_payload = {
                "expected_version": expected_version,
                "key_digest": key_digest,
                "request_digest": req_digest,
                "client_ref": payload.get("client_ref"),
                "user_body": payload["body"],
                "assistant_body": out["assistant_body"],
                "locale": out.get("locale") or conv.get("locale") or "ar-EG",
                "branch_id": out.get("resolved_branch_id") or (str(branch_id) if branch_id else None),
                "intent": out.get("intent") or "faq",
                "source_refs": out.get("citations") or [],
                "candidates": out.get("candidates") or [],
                "draft": out.get("draft") if out.get("draft") is not None else {},
                "cancel_pending": bool(out.get("cancel_pending")),
                "cancel_reason": out.get("cancel_reason") or "invalidated",
                "preserve_pending_on_locale_switch": bool(out.get("preserve_pending_on_locale_switch")),
                "stage_action": out.get("stage_action"),
            }
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True, expected_audience="patient")
                committed = db.scalar(
                    text("SELECT assistant_commit_turn(:clinic, :conv, CAST(:body AS jsonb), :req)"),
                    {"clinic": clinic_id, "conv": conversation_id, "body": json.dumps(commit_payload, default=str), "req": request_id},
                )
                self._touch(db)
                return committed
        except AssistantError as exc:
            self._deny("assistant_message_send", "conversation", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("assistant_message_send", "conversation", mapped.code, raw_token, request_id)
            raise mapped from None

    # ------------------------------------------------------------------
    # Bound pending-action decision delegating to REAL Feature 009 BookingService
    # ------------------------------------------------------------------

    def decide_pending_action(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        action_id: UUID,
        payload: dict[str, Any],
        *,
        expected_version: int,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        key_digest = sha256_hex(idempotency_key)
        req_digest = canonical_digest({
            "op": "assistant_action_decision",
            "clinic_id": str(clinic_id),
            "branch_id": str(branch_id),
            "action_id": str(action_id),
            "expected_version": expected_version,
            "body": payload,
        })
        claim_body = {
            **payload,
            "expected_version": expected_version,
            "key_digest": key_digest,
            "request_digest": req_digest,
        }
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True, expected_audience="patient")
                claimed = db.scalar(
                    text("SELECT assistant_claim_pending_action(:clinic, :branch, :act, CAST(:body AS jsonb), :req)"),
                    {
                        "clinic": clinic_id,
                        "branch": branch_id,
                        "act": action_id,
                        "body": json.dumps(claim_body, default=str),
                        "req": request_id,
                    },
                )
                self._touch(db)
        except AssistantError as exc:
            self._deny("assistant_action_decide", "pending_action", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("assistant_action_decide", "pending_action", mapped.code, raw_token, request_id)
            raise mapped from None

        outcome = claimed.get("outcome")
        if claimed.get("replayed") or outcome == "declined":
            return claimed
        if outcome == "expired":
            raise AssistantError("expired")
        if outcome == "terms_changed":
            raise AssistantError("conflict", detail_code="terms_changed", current_terms=claimed.get("current_terms"))
        if outcome in ("slot_unavailable", "conflict"):
            raise AssistantError("conflict", detail_code=outcome)

        # Claimed == "processing": execute atomically through REAL Feature 009 BookingService!
        if self.booking_service is None:
            self._finalize_action(
                clinic_id, branch_id, action_id,
                status="failed", outcome_ref="booking_unavailable",
                message="Booking service is unavailable. No appointment change was reported.",
                receipt=None, key_digest=None, req_digest=None,
                raw_token=raw_token, csrf=csrf, origin=origin, request_id=request_id,
            )
            raise AssistantError("unavailable")

        act = claimed["action"]
        quote = act["quote"]
        locale = claimed.get("conversation_locale") or "ar-EG"
        op = act["operation"]
        booking_key = f"ai014-{action_id.hex[:24]}"

        try:
            if op == "book":
                booking_res = self.booking_service.create_or_hold(
                    clinic_id,
                    branch_id,
                    "confirm",
                    {
                        "slot_id": str(act["slot_id"]),
                        "doctor_id": str(quote["doctor_id"]),
                        "service_id": str(quote["service_id"]),
                        "expected_slot_version": int(quote["slot_version"]),
                        "expected_starts_at": quote["starts_at"],
                        "expected_pricing_id": str(quote["pricing_id"]),
                        "expected_price_version": int(quote["price_version"]),
                        "expected_amount_minor": int(quote["amount_minor"]),
                        "expected_currency": quote["currency"],
                        "expected_policy_version": int(quote["policy_version"]),
                        "agreed_to_terms": True,
                        "source": "assisted",
                    },
                    idempotency_key=booking_key,
                    raw_token=raw_token,
                    csrf=csrf,
                    origin=origin,
                    request_id=request_id,
                )
            elif op == "cancel":
                booking_res = self.booking_service.cancel(
                    clinic_id,
                    branch_id,
                    UUID(str(act["appointment_id"])),
                    {
                        "reason_code": "patient_requested",
                        "expected_policy_version": int(act["policy_version"]),
                    },
                    revision=int(claimed.get("appointment_version") or quote.get("appointment_version") or 1),
                    idempotency_key=booking_key,
                    raw_token=raw_token,
                    csrf=csrf,
                    origin=origin,
                    request_id=request_id,
                )
            elif op == "reschedule":
                booking_res = self.booking_service.reschedule(
                    clinic_id,
                    branch_id,
                    UUID(str(act["appointment_id"])),
                    {
                        "target_slot_id": str(act["slot_id"]),
                        "doctor_id": str(quote["doctor_id"]),
                        "service_id": str(quote["service_id"]),
                        "expected_slot_version": int(quote["slot_version"]),
                        "expected_starts_at": quote["starts_at"],
                        "expected_pricing_id": str(quote["pricing_id"]),
                        "expected_price_version": int(quote["price_version"]),
                        "expected_amount_minor": int(quote["amount_minor"]),
                        "expected_currency": quote["currency"],
                        "expected_policy_version": int(quote["policy_version"]),
                        "agreed_to_terms": True,
                        "reason_code": "visit_rescheduled",
                    },
                    revision=int(claimed.get("appointment_version") or quote.get("appointment_version") or 1),
                    idempotency_key=booking_key,
                    raw_token=raw_token,
                    csrf=csrf,
                    origin=origin,
                    request_id=request_id,
                )
            else:
                raise AssistantError("validation_error")
        except BookingError as exc:
            fail_msg = (
                "تعذر إتمام الإجراء لأن الموعد أو السعر تغير. لم يتم الإبلاغ عن نجاح أي تغيير."
                if locale == "ar-EG"
                else "The appointment action could not be completed because availability or terms changed. No success was reported."
            )
            self._finalize_action(
                clinic_id, branch_id, action_id,
                status="failed", outcome_ref=exc.detail_code, message=fail_msg,
                receipt=None, key_digest=None, req_digest=None,
                raw_token=raw_token, csrf=csrf, origin=origin, request_id=request_id,
            )
            raise AssistantError(exc.code, detail_code=exc.detail_code, current_terms=exc.current_terms) from None

        receipt = booking_res.get("receipt") or booking_res.get("successor") or booking_res
        pub_ref = receipt.get("public_reference") or str(receipt.get("id") or "")
        ok_msg = (
            f"تم التأكيد والتنفيذ بنجاح عبر نظام الحجز المعتمد. رقم المرجع: {pub_ref}."
            if locale == "ar-EG"
            else f"Confirmed and completed through the booking authority. Reference: {pub_ref}."
        )
        return self._finalize_action(
            clinic_id, branch_id, action_id,
            status="executed", outcome_ref=pub_ref, message=ok_msg,
            receipt=booking_res, key_digest=key_digest, req_digest=req_digest,
            raw_token=raw_token, csrf=csrf, origin=origin, request_id=request_id,
        )

    def _finalize_action(
        self,
        clinic_id: UUID,
        branch_id: UUID,
        action_id: UUID,
        *,
        status: str,
        outcome_ref: str,
        message: str,
        receipt: dict[str, Any] | None,
        key_digest: str | None,
        req_digest: str | None,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        with self.engine.begin() as db:
            self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True, expected_audience="patient")
            finished = db.scalar(
                text("SELECT assistant_finish_pending_action(:clinic, :branch, :act, CAST(:body AS jsonb), :req)"),
                {
                    "clinic": clinic_id,
                    "branch": branch_id,
                    "act": action_id,
                    "body": json.dumps(
                        {
                            "status": status,
                            "outcome_ref": outcome_ref,
                            "message": message,
                            "receipt": receipt,
                            "key_digest": key_digest,
                            "request_digest": req_digest,
                            "status_code": 200,
                        },
                        default=str,
                    ),
                    "req": request_id,
                },
            )
            self._touch(db)
            return finished

    # ------------------------------------------------------------------
    # Durable handoff (E12: case ID ONLY after persistence; truthful fallback on failure)
    # ------------------------------------------------------------------

    def request_handoff(
        self,
        clinic_id: UUID,
        conversation_id: UUID,
        payload: dict[str, Any],
        *,
        locale: str,
        idempotency_key: str,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        fallback: dict[str, Any] | None = None
        try:
            # Read approved fallback contact first so even if ticket insert fails, we return approved contact + ZERO case ID!
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True, expected_audience="patient")
                conv_data = db.scalar(
                    text("SELECT assistant_get_conversation(:clinic, :conv, :req)"),
                    {"clinic": clinic_id, "conv": conversation_id, "req": request_id},
                )
                fallback = (conv_data or {}).get("fallback_contact")

            if self.handoff_fault_injector is not None:
                self.handoff_fault_injector()

            enriched = {
                **payload,
                "locale": locale,
                "key_digest": sha256_hex(idempotency_key),
                "request_digest": canonical_digest({
                    "op": "assistant_handoff",
                    "clinic_id": str(clinic_id),
                    "conversation_id": str(conversation_id),
                    "body": payload,
                }),
            }
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True, expected_audience="patient")
                result = db.scalar(
                    text("SELECT assistant_create_handoff(:clinic, :conv, CAST(:body AS jsonb), :req)"),
                    {
                        "clinic": clinic_id,
                        "conv": conversation_id,
                        "body": json.dumps(enriched, default=str),
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except AssistantError as exc:
            self._deny("assistant_handoff", "support_ticket", exc.code, raw_token, request_id)
            raise
        except Exception:
            # E12: Ticket write failed -> ZERO case number returned, explicit failure + approved fallback contact!
            self._deny("assistant_handoff", "support_ticket", "unavailable", raw_token, request_id)
            raise AssistantError(
                "unavailable",
                detail_code="handoff_persistence_failed",
                fallback_contact=fallback,
            ) from None

    # ------------------------------------------------------------------
    # R05 Staff handoff queue
    # ------------------------------------------------------------------

    def list_handoffs(
        self,
        clinic_id: UUID,
        *,
        branch_id: UUID | None,
        status: str | None,
        raw_token: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=None, origin=None, write=False, expected_audience="staff")
                result = db.scalar(
                    text("SELECT assistant_list_handoffs(:clinic, :branch, :status, :req)"),
                    {"clinic": clinic_id, "branch": branch_id, "status": status, "req": request_id},
                )
                self._touch(db)
                return result
        except AssistantError as exc:
            self._deny("assistant_handoff", "support_ticket", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("assistant_handoff", "support_ticket", mapped.code, raw_token, request_id)
            raise mapped from None

    def acknowledge_handoff(
        self,
        clinic_id: UUID,
        ticket_id: UUID,
        payload: dict[str, Any],
        *,
        expected_version: int,
        raw_token: str | None,
        csrf: str | None,
        origin: str | None,
        request_id: str,
    ) -> dict[str, Any]:
        try:
            with self.engine.begin() as db:
                self._authenticate(db, raw_token=raw_token, csrf=csrf, origin=origin, write=True, expected_audience="staff")
                result = db.scalar(
                    text("SELECT assistant_ack_handoff(:clinic, :ticket, CAST(:body AS jsonb), :req)"),
                    {
                        "clinic": clinic_id,
                        "ticket": ticket_id,
                        "body": json.dumps({**payload, "expected_version": expected_version}, default=str),
                        "req": request_id,
                    },
                )
                self._touch(db)
                return result
        except AssistantError as exc:
            self._deny("assistant_handoff", "support_ticket", exc.code, raw_token, request_id)
            raise
        except SQLAlchemyError as exc:
            mapped = _map_db_error(exc)
            self._deny("assistant_handoff", "support_ticket", mapped.code, raw_token, request_id)
            raise mapped from None
