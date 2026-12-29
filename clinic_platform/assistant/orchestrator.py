"""Deterministic LangGraph supervisor adapter for Feature 014 grounded clinic reception.

LangGraph ``StateGraph`` is used strictly as a deterministic typed-transition adapter over
specialist nodes (safety/handoff -> pending decision -> parse/extract -> domain/RAG -> response).
No model node holds database write access, credentials, or booking mutation privileges.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
import hashlib
import json
import re
from typing import Any, Callable, TypedDict
from zoneinfo import ZoneInfo

from langgraph.graph import END, START, StateGraph

from clinic_platform.assistant.corpus import CorpusMatch, normalize_bilingual, rank_scoped_chunks
from clinic_platform.assistant.extractor import (
    CAIRO_TZ,
    GeminiExtractorAdapter,
    ParsedTurn,
    UsageEvent,
    parse_turn_locally,
)


def _format_egp(amount_minor: int, locale: str) -> str:
    major = amount_minor / 100.0
    formatted = f"{major:,.2f}"
    return f"{formatted} ج.م" if locale == "ar-EG" else f"{formatted} EGP"


def _payload_digest(payload: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    ).hexdigest()


_LANGUAGE_ONLY_SWITCH_RE = re.compile(
    r"^(?:english|arabic|switch\s+to\s+(?:english|arabic)|in\s+(?:english|arabic)|عربي|بالعربي|انجليزي|بالإنجليزي|بالانجليزي|غير\s+اللغه)$",
    re.IGNORECASE,
)


class ReceptionState(TypedDict, total=False):
    user_text: str
    locale: str
    explicit_locale: str | None
    now_utc: datetime
    request_id: str
    context: dict[str, Any]
    selected_branch_id: str | None
    selected_doctor_id: str | None
    selected_slot_id: str | None
    selected_appointment_id: str | None
    sort_preference: str | None
    bound_action_id: str | None
    within_budget: bool
    search_chunks_fn: Callable[[str | None, str | None, str], list[dict[str, Any]]]
    # Computed fields through nodes
    parsed: ParsedTurn
    usage_events: list[UsageEvent]
    intent: str
    cancel_pending: bool
    cancel_reason: str
    preserve_pending_on_locale_switch: bool
    trigger_decision: str | None  # "confirm" | "decline" | None
    trigger_handoff: bool
    handoff_trigger: str
    citations: list[dict[str, Any]]
    candidates: list[dict[str, Any]]
    stage_action: dict[str, Any] | None
    draft: dict[str, Any]
    assistant_body: str
    resolved_branch_id: str | None
    done: bool


def _static_emergency_copy(locale: str, contact: dict[str, Any]) -> str:
    phone = contact.get("phone") or "+20200000000"
    if locale == "ar-EG":
        return (
            "تنبيه طوارئ: لو في ألم شديد في الصدر أو صعوبة في التنفس أو نزيف شديد أو إغماء، "
            "اتصل بالإسعاف فوراً على 123 أو توجه لأقرب طوارئ مستشفى الآن. "
            "المساعد لا يراقب الحالات الطبية ولا يقدم تشخيصاً. "
            f"وللتواصل المباشر مع استقبال العيادة: {phone}."
        )
    return (
        "Emergency guidance: If you are experiencing chest pain, difficulty breathing, severe bleeding, "
        "or fainting, call local emergency services (123 in Egypt) or go to the nearest emergency department immediately. "
        "This assistant does not monitor medical emergencies or provide clinical triage. "
        f"Direct clinic reception phone: {phone}."
    )


def _static_medical_boundary_copy(locale: str, contact: dict[str, Any]) -> str:
    phone = contact.get("phone") or "+20200000000"
    if locale == "ar-EG":
        return (
            "أنا مساعد إداري لحجز ومعلومات العيادة فقط، ولا أستطيع تقديم تشخيص طبي أو وصف أدوية أو خطط علاج أو تفسير تحاليل. "
            "تواصل مع طبيب مختص أو احجز كشفاً مباشراً. "
            f"رقم استقبال العيادة: {phone}."
        )
    return (
        "I provide administrative reception assistance only and cannot diagnose symptoms, prescribe medication, "
        "recommend treatments, or interpret lab results. Please consult a qualified clinician or book an appointment directly. "
        f"Clinic reception phone: {phone}."
    )


class GroundedReceptionOrchestrator:
    """Compiled LangGraph ``StateGraph`` deterministic supervisor over typed specialist nodes."""

    def __init__(self, extractor: GeminiExtractorAdapter | None = None) -> None:
        self.extractor = extractor or GeminiExtractorAdapter()
        graph = StateGraph(ReceptionState)
        graph.add_node("parse_and_safety", self._parse_and_safety_node)
        graph.add_node("pending_decision", self._pending_decision_node)
        graph.add_node("optional_extract", self._optional_extract_node)
        graph.add_node("domain_resolve", self._domain_resolve_node)

        graph.add_edge(START, "parse_and_safety")
        graph.add_conditional_edges(
            "parse_and_safety",
            lambda s: "end" if s.get("done") else "pending_decision",
            {"end": END, "pending_decision": "pending_decision"},
        )
        graph.add_conditional_edges(
            "pending_decision",
            lambda s: "end" if s.get("done") else "optional_extract",
            {"end": END, "optional_extract": "optional_extract"},
        )
        graph.add_edge("optional_extract", "domain_resolve")
        graph.add_edge("domain_resolve", END)
        self._app = graph.compile()

    def run_turn(self, state: ReceptionState) -> ReceptionState:
        return self._app.invoke(state)

    def _parse_and_safety_node(self, state: ReceptionState) -> dict[str, Any]:
        ctx = state["context"]
        conv = ctx.get("conversation") or {}
        pending = ctx.get("pending_action")
        draft = dict(conv.get("draft") or {})
        branches = ctx.get("branches") or []
        offerings = ctx.get("offerings") or []
        contact = ctx.get("fallback_contact") or {}

        parsed = parse_turn_locally(
            state["user_text"],
            now_utc=state["now_utc"],
            branches=branches,
            offerings=offerings,
            current_locale=conv.get("locale") or state.get("locale") or "ar-EG",
            explicit_locale=state.get("explicit_locale"),
            draft=draft,
            has_pending_action=pending is not None,
        )
        locale = parsed.locale

        # 1. Urgent emergency interrupt (zero LLM, invalidates pending action — E10 / E15)
        if parsed.is_urgent:
            return {
                "parsed": parsed,
                "locale": locale,
                "intent": "urgent_safety",
                "cancel_pending": pending is not None,
                "cancel_reason": "invalidated_urgent_safety",
                "assistant_body": _static_emergency_copy(locale, contact),
                "citations": [],
                "candidates": [],
                "stage_action": None,
                "draft": {},
                "usage_events": [],
                "done": True,
            }

        # 2. Explicit staff / complaint request (bypasses LLM, invalidates pending action — E10 / E12)
        if parsed.is_human_request:
            return {
                "parsed": parsed,
                "locale": locale,
                "intent": "human",
                "cancel_pending": pending is not None,
                "cancel_reason": "invalidated_human_handoff",
                "trigger_handoff": True,
                "handoff_trigger": "complaint_requested" if "شكو" in parsed.normalized_text or "complain" in parsed.normalized_text else "human_requested",
                "assistant_body": "",
                "citations": [],
                "candidates": [],
                "stage_action": None,
                "draft": {},
                "usage_events": [],
                "done": True,
            }

        # 3. Clinical advice / diagnosis boundary refusal (zero LLM — E15)
        if parsed.is_medical_boundary:
            return {
                "parsed": parsed,
                "locale": locale,
                "intent": "medical_boundary",
                "cancel_pending": False,
                "assistant_body": _static_medical_boundary_copy(locale, contact),
                "citations": [],
                "candidates": [],
                "stage_action": None,
                "draft": draft,
                "usage_events": [],
                "done": True,
            }

        # 4. Language-only switch preserves resolved slot/pending proposal without auto-confirming (E17)
        if _LANGUAGE_ONLY_SWITCH_RE.match(parsed.normalized_text):
            new_locale = "en-EG" if ("english" in parsed.normalized_text or "انجليز" in parsed.normalized_text) else "ar-EG"
            if pending is not None:
                quote = pending.get("quote") or {}
                body = self._format_proposal_summary(pending["operation"], quote, new_locale)
                return {
                    "parsed": parsed,
                    "locale": new_locale,
                    "intent": "locale_switch",
                    "preserve_pending_on_locale_switch": True,
                    "assistant_body": body,
                    "citations": [],
                    "candidates": [],
                    "stage_action": None,
                    "draft": draft,
                    "usage_events": [],
                    "done": True,
                }
            if draft.get("selected_slot_id"):
                slot_label = draft.get("resolved_slot_label") or f"{draft.get('resolved_date', '')} {draft.get('resolved_time', '')} Africa/Cairo"
                fee_str = _format_egp(int(draft.get("amount_minor") or 0), new_locale)
                body = (
                    f"Switched display language to English. Kept your selected slot: {slot_label} ({fee_str}). Reply to book or ask another question."
                    if new_locale == "en-EG"
                    else f"تم تغيير لغة العرض للعربية مع الاحتفاظ بالموعد المختار: {slot_label} ({fee_str}). أخبرني إذا كنت تريد تجهيز الحجز."
                )
                return {
                    "parsed": parsed,
                    "locale": new_locale,
                    "intent": "locale_switch",
                    "assistant_body": body,
                    "citations": [],
                    "candidates": [],
                    "stage_action": None,
                    "draft": draft,
                    "usage_events": [],
                    "done": True,
                }

        return {
            "parsed": parsed,
            "locale": locale,
            "usage_events": [],
            "draft": draft,
            "done": False,
        }

    def _pending_decision_node(self, state: ReceptionState) -> dict[str, Any]:
        ctx = state["context"]
        pending = ctx.get("pending_action")
        parsed = state["parsed"]
        locale = state["locale"]
        draft = dict(state.get("draft") or {})

        # Case A: No active pending action, yet user sent bare YES/NO (E09)
        if pending is None:
            if parsed.confirmation in ("affirmative", "negative"):
                body = (
                    "لا يوجد مقترح موعد معلق حالياً للتأكيد أو الرفض. لم يتم إنشاء أو تعديل أو إلغاء أي موعد."
                    if locale == "ar-EG"
                    else "There is no pending appointment proposal to confirm or decline. No appointment was created, changed, or cancelled."
                )
                return {
                    "intent": "no_pending_action",
                    "assistant_body": body,
                    "citations": [],
                    "candidates": [],
                    "stage_action": None,
                    "draft": draft,
                    "done": True,
                }
            if parsed.is_stop:
                body = (
                    "تم إيقاف المسودة الحالية. لم يتم إلغاء أو تغيير أي موعد مؤكد."
                    if locale == "ar-EG"
                    else "Current draft cleared. No confirmed appointment was cancelled or changed."
                )
                return {
                    "intent": "stop",
                    "assistant_body": body,
                    "citations": [],
                    "candidates": [],
                    "stage_action": None,
                    "draft": {},
                    "done": True,
                }
            return {"done": False}

        # Case B: Active pending proposal exists!
        # B1. Corrected affirmative ("أيوه بس غير الفرع" / "Yes, but at 8 instead") -> INVALIDATE immediately, ZERO writes! (US2 / E09)
        if parsed.confirmation == "correction":
            branches = ctx.get("branches") or []
            branch_names = ", ".join(
                (b["name_ar"] if locale == "ar-EG" else b["name_en"]) for b in branches
            )
            body = (
                f"تم إلغاء المقترح السابق ولم يتم تنفيذ أي تغيير على موعدك. "
                f"اختر الفرع أو الموعد الجديد المطلوب ({branch_names}) لنجهز لك مراجعة جديدة قبل أي تأكيد."
                if locale == "ar-EG"
                else f"The previous proposal has been invalidated and no change was made to your appointment. "
                f"Please specify the new branch or time ({branch_names}) so I can prepare a fresh review before confirmation."
            )
            return {
                "intent": "proposal_invalidated",
                "cancel_pending": True,
                "cancel_reason": "invalidated_by_correction",
                "assistant_body": body,
                "citations": [],
                "candidates": [
                    {
                        "kind": "branch",
                        "branch_id": b["id"],
                        "label": b["name_ar"] if locale == "ar-EG" else b["name_en"],
                    }
                    for b in branches
                ],
                "stage_action": None,
                "draft": {
                    "intent": pending["operation"],
                    "appointment_id": pending.get("appointment_id"),
                    "branch_id": parsed.branch_id,
                },
                "done": True,
            }

        # B2. Exact standalone negative or stop -> decline ONLY the proposal, never cancel confirmed visit (E09)
        if parsed.confirmation == "negative" or parsed.is_stop:
            return {
                "intent": "decline",
                "trigger_decision": "decline",
                "done": True,
            }

        # B3. Exact standalone affirmative -> ONLY if explicitly bound to the current displayed proposal!
        if parsed.confirmation == "affirmative":
            bound_id = state.get("bound_action_id")
            if bound_id and str(bound_id) == str(pending["id"]):
                return {
                    "intent": "confirm",
                    "trigger_decision": "confirm",
                    "done": True,
                }
            quote = pending.get("quote") or {}
            body = (
                f"يرجى استخدام زر التأكيد أو ربط الرد بالمقترح المعروض حالياً ({self._format_proposal_short(pending['operation'], quote, locale)}). لم يتم تنفيذ أي تغيير بعد."
                if locale == "ar-EG"
                else f"Please confirm using the explicit confirmation control bound to the currently displayed proposal ({self._format_proposal_short(pending['operation'], quote, locale)}). No change has been made yet."
            )
            return {
                "intent": "confirm_unbound",
                "assistant_body": body,
                "citations": [],
                "candidates": [],
                "stage_action": None,
                "draft": draft,
                "done": True,
            }

        # B4. Any other message while a proposal is pending does NOT confirm it.
        quote = pending.get("quote") or {}
        body = (
            f"يوجد مقترح معلق بانتظار قرارك: {self._format_proposal_short(pending['operation'], quote, locale)}. "
            "اضغط تأكيد أو رفض، أو أرسل (نعم/لا)، أو اكتب تعديل لإلغاء المقترح وبدء مراجعة جديدة. لم يتم تنفيذ أي تغيير."
            if locale == "ar-EG"
            else f"A proposal is awaiting your decision: {self._format_proposal_short(pending['operation'], quote, locale)}. "
            "Please Confirm or Decline, or request an edit to invalidate it and review a fresh option. No change has been made."
        )
        return {
            "intent": "pending_reminder",
            "assistant_body": body,
            "citations": [],
            "candidates": [],
            "stage_action": None,
            "draft": draft,
            "done": True,
        }

    def _optional_extract_node(self, state: ReceptionState) -> dict[str, Any]:
        parsed = state["parsed"]
        if not parsed.needs_llm:
            return {}
        ctx = state["context"]
        cfg = ctx.get("config") or {}
        recent = [m.get("body", "") for m in (ctx.get("recent_messages") or []) if m.get("role") == "user"]
        extracted, usage = self.extractor.extract_if_available(
            user_text=state["user_text"],
            preceding_fragments=recent,
            locale=state["locale"],
            request_id=state["request_id"],
            within_budget=state.get("within_budget", True),
            model_key_override=cfg.get("model_key"),
        )
        usage_events = list(state.get("usage_events") or [])
        if usage is not None:
            usage_events.append(usage)
        if extracted is None:
            return {"usage_events": usage_events}

        # Validate extracted intent against safe allowlist (model can NEVER confirm a mutation)
        updated = ParsedTurn(
            intent=extracted.intent,
            locale=parsed.locale,
            normalized_text=parsed.normalized_text,
            confirmation="none",
            branch_id=parsed.branch_id,
            branch_hint=parsed.branch_hint or extracted.branch_hint,
            doctor_ids=parsed.doctor_ids,
            doctor_hint=parsed.doctor_hint or extracted.doctor_hint,
            resolved_date=parsed.resolved_date or extracted.absolute_date,
            resolved_time=parsed.resolved_time or extracted.time_hhmm,
            time_window=parsed.time_window if parsed.time_window != "any" else extracted.time_window,
            sort_preference=parsed.sort_preference if parsed.sort_preference != "relevance" else extracted.sort_preference,
            ambiguity_flags=tuple(sorted(set(parsed.ambiguity_flags) | set(extracted.ambiguity_flags))),
            needs_llm=False,
            extraction_source="gemini",
        )
        return {"parsed": updated, "usage_events": usage_events}

    def _domain_resolve_node(self, state: ReceptionState) -> dict[str, Any]:
        ctx = state["context"]
        parsed = state["parsed"]
        locale = state["locale"]
        now_cairo = state["now_utc"].astimezone(CAIRO_TZ)
        today_cairo = now_cairo.date()
        branches = ctx.get("branches") or []
        offerings = ctx.get("offerings") or []
        slots = ctx.get("slots") or []
        visits = ctx.get("visits") or []
        contact = ctx.get("fallback_contact") or {}
        cfg = ctx.get("config") or {}
        proposals_enabled = bool((cfg.get("policy") or {}).get("proposals_enabled", True))
        draft = dict(state.get("draft") or {})
        usage_events = list(state.get("usage_events") or [])

        effective_branch = (
            state.get("selected_branch_id")
            or parsed.branch_id
            or draft.get("branch_id")
            or (branches[0]["id"] if len(branches) == 1 else None)
        )
        effective_sort = state.get("sort_preference") or parsed.sort_preference or "relevance"

        # 0. Check Cairo time/date ambiguity flags (E17)
        for flag in parsed.ambiguity_flags:
            if flag.startswith("meridiem_missing:"):
                hr = int(flag.split(":", 1)[1])
                resolved_date = parsed.resolved_date or (today_cairo + timedelta(days=1)).isoformat()
                draft.update({
                    "intent": parsed.intent,
                    "pending_hour": hr,
                    "pending_minute": 0,
                    "resolved_date": resolved_date,
                    "branch_id": effective_branch,
                    "doctor_ids": list(parsed.doctor_ids),
                })
                body = (
                    f"تقصد الساعة {hr} صباحاً أم مساءً بتوقيت القاهرة (Africa/Cairo) يوم {resolved_date}؟"
                    if locale == "ar-EG"
                    else f"Did you mean {hr}:00 AM or {hr}:00 PM Cairo time (Africa/Cairo) on {resolved_date}?"
                )
                return {
                    "intent": "clarify",
                    "assistant_body": body,
                    "citations": [],
                    "candidates": [],
                    "stage_action": None,
                    "draft": draft,
                    "resolved_branch_id": effective_branch,
                    "usage_events": usage_events,
                }
            if flag == "dst_nonexistent":
                body = (
                    "الوقت المطلوب غير موجود في توقيت القاهرة المحلي (Africa/Cairo) بسبب تغيير التوقيت الصيفي. يرجى اختيار ساعة أخرى متاحة."
                    if locale == "ar-EG"
                    else "That local wall time does not exist in Africa/Cairo due to daylight saving transition. Please choose another available time."
                )
                return {
                    "intent": "clarify",
                    "assistant_body": body,
                    "citations": [],
                    "candidates": [],
                    "stage_action": None,
                    "draft": draft,
                    "resolved_branch_id": effective_branch,
                    "usage_events": usage_events,
                }
            if flag == "dst_ambiguous":
                body = (
                    "الوقت المطلوب يتكرر مرتين في توقيت القاهرة المحلي (Africa/Cairo) بسبب انتهاء التوقيت الصيفي. يرجى تحديد الموعد الأول أم الثاني (أو اختيار ساعة أخرى)."
                    if locale == "ar-EG"
                    else "That local time occurs twice in Africa/Cairo during the daylight saving fallback. Please clarify the first or second occurrence (or pick another slot)."
                )
                return {
                    "intent": "clarify",
                    "assistant_body": body,
                    "citations": [],
                    "candidates": [],
                    "stage_action": None,
                    "draft": draft,
                    "resolved_branch_id": effective_branch,
                    "usage_events": usage_events,
                }

        # 1. Greeting
        if parsed.intent == "greeting":
            policy = cfg.get("policy") or {}
            clinic_name = ctx["clinic"]["name_ar"] if locale == "ar-EG" else ctx["clinic"]["name_en"]
            greeting = (
                policy.get("greeting_ar")
                or f"أهلاً بك في {clinic_name}. أقدر أساعدك في معلومات العيادة المعتمدة وأسعار الكشف الحالية والمواعيد المتاحة أو تجهيز حجز وتعديل وإلغاء."
                if locale == "ar-EG"
                else policy.get("greeting_en")
                or f"Welcome to {clinic_name}. I can help with approved clinic info, live consultation fees, real appointment availability, or preparing a booking, reschedule, or cancellation."
            )
            return {
                "intent": "greeting",
                "assistant_body": greeting,
                "citations": [],
                "candidates": [],
                "stage_action": None,
                "draft": draft,
                "resolved_branch_id": effective_branch,
                "usage_events": usage_events,
            }

        # Helper to run scoped RAG (at most 1 optional query embedding per turn)
        def _query_rag() -> tuple[CorpusMatch | None, str]:
            search_fn = state.get("search_chunks_fn")
            if search_fn is None:
                return None, "no_evidence"
            raw_chunks = search_fn(effective_branch, locale, state["user_text"])
            if not raw_chunks:
                # Fallback to clinic's other supported locale ONLY if exact same clinic published it
                raw_chunks = search_fn(effective_branch, None, state["user_text"])
            q_emb, emb_usage = self.extractor.embed_query_if_available(
                query=state["user_text"],
                request_id=state["request_id"],
                within_budget=state.get("within_budget", True),
                call_index=len(usage_events) + 1,
            )
            if emb_usage is not None:
                usage_events.append(emb_usage)
            return rank_scoped_chunks(
                state["user_text"],
                raw_chunks,
                query_embedding=q_emb,
                expected_embedding_model="gemini-embedding-001" if q_emb is not None else None,
            )

        # 2. Live consultation fee inquiry (US1 primary scenario: "عن سعر الكشف بكرة" at a named branch!)
        if parsed.intent == "fee_inquiry":
            target_day_str = parsed.resolved_date or (today_cairo + timedelta(days=1)).isoformat()
            branch_offerings = [o for o in offerings if not effective_branch or o["branch_id"] == effective_branch]
            if effective_branch is None and len(branches) > 1:
                branch_list = "، ".join(b["name_ar"] for b in branches) if locale == "ar-EG" else ", ".join(b["name_en"] for b in branches)
                body = (
                    f"أي فرع تقصد لحساب سعر الكشف ليوم {target_day_str} بتوقيت القاهرة (Africa/Cairo)؟ الفروع المتاحة: {branch_list}."
                    if locale == "ar-EG"
                    else f"Which branch would you like the consultation fee for on {target_day_str} (Africa/Cairo)? Available branches: {branch_list}."
                )
                return {
                    "intent": "fee_inquiry",
                    "assistant_body": body,
                    "citations": [],
                    "candidates": [
                        {"kind": "branch", "branch_id": b["id"], "label": b["name_ar"] if locale == "ar-EG" else b["name_en"]}
                        for b in branches
                    ],
                    "stage_action": None,
                    "draft": {**draft, "intent": "fee_inquiry", "resolved_date": target_day_str},
                    "resolved_branch_id": None,
                    "usage_events": usage_events,
                }

            if parsed.doctor_ids:
                doc_filtered = [o for o in branch_offerings if o["doctor_id"] in parsed.doctor_ids]
                if doc_filtered:
                    branch_offerings = doc_filtered

            rag_match, _ = _query_rag()
            citations: list[dict[str, Any]] = []
            if rag_match is not None:
                citations.append({
                    "source_key": rag_match.source_key,
                    "title": rag_match.title,
                    "revision": rag_match.revision,
                    "published_at": rag_match.published_at,
                })

            if not branch_offerings:
                body = (
                    f"لا توجد تسعيرة كشف فعّالة مسجلة حالياً لهذا الفرع بتاريخ {target_day_str} (Africa/Cairo). يمكنك التواصل مع استقبال العيادة على {contact.get('phone', '')}."
                    if locale == "ar-EG"
                    else f"No active consultation pricing is currently published for this branch on {target_day_str} (Africa/Cairo). Contact reception at {contact.get('phone', '')}."
                )
                return {
                    "intent": "fee_inquiry",
                    "assistant_body": body,
                    "citations": citations,
                    "candidates": [],
                    "stage_action": None,
                    "draft": draft,
                    "resolved_branch_id": effective_branch,
                    "usage_events": usage_events,
                }

            # Apply X09 explicit preference ordering
            if effective_sort == "price":
                branch_offerings.sort(key=lambda o: (o["amount_minor"], o["doctor_name_en"]))

            day_slots = [
                s for s in slots
                if (not effective_branch or s["branch_id"] == effective_branch)
                and s["local_day"] == target_day_str
            ]
            lines: list[str] = []
            candidates: list[dict[str, Any]] = []
            for off in branch_offerings[:4]:
                doc_lbl = off["doctor_name_ar"] if locale == "ar-EG" else off["doctor_name_en"]
                br_lbl = off["branch_name_ar"] if locale == "ar-EG" else off["branch_name_en"]
                fee_str = _format_egp(int(off["amount_minor"]), locale)
                next_s = next((s for s in day_slots if s["doctor_id"] == off["doctor_id"] and s["branch_id"] == off["branch_id"]), None)
                slot_note = (
                    f" (أقرب موعد متاح {next_s['local_day']} {next_s['local_time']} Africa/Cairo)"
                    if (next_s and locale == "ar-EG")
                    else f" (earliest live slot {next_s['local_day']} {next_s['local_time']} Africa/Cairo)"
                    if next_s
                    else ""
                )
                lines.append(f"- {doc_lbl} — {br_lbl}: {fee_str}{slot_note}")
                candidates.append({
                    "kind": "offering",
                    "branch_id": off["branch_id"],
                    "doctor_id": off["doctor_id"],
                    "service_id": off["service_id"],
                    "label": f"{doc_lbl} · {br_lbl}",
                    "amount_minor": off["amount_minor"],
                    "currency": off["currency"],
                    "slot_id": next_s["id"] if next_s else None,
                    "local_day": next_s["local_day"] if next_s else target_day_str,
                    "local_time": next_s["local_time"] if next_s else None,
                })

            header = (
                f"الأسعار الفعلية الحالية ليوم {target_day_str} بتوقيت القاهرة (Africa/Cairo) من جدول العيادة المباشر:"
                if locale == "ar-EG"
                else f"Current live consultation fees for {target_day_str} (Africa/Cairo) from the clinic schedule:"
            )
            policy_note = ""
            if rag_match is not None:
                src_label = f"{rag_match.title} (rev {rag_match.revision})"
                policy_note = (
                    f"\nسياسة العيادة المعتمدة ({src_label}): {rag_match.body}"
                    if locale == "ar-EG"
                    else f"\nApproved clinic policy ({src_label}): {rag_match.body}"
                )
            body = header + "\n" + "\n".join(lines) + policy_note
            return {
                "intent": "fee_inquiry",
                "assistant_body": body,
                "citations": citations,
                "candidates": candidates,
                "stage_action": None,
                "draft": {**draft, "intent": "fee_inquiry", "branch_id": effective_branch, "resolved_date": target_day_str},
                "resolved_branch_id": effective_branch,
                "usage_events": usage_events,
            }

        # 3. Booking / Availability / Search (with E01 disambiguation & X09 explainable ranking)
        if parsed.intent in ("book", "availability", "search"):
            filtered_slots = list(slots)
            if effective_branch:
                filtered_slots = [s for s in filtered_slots if s["branch_id"] == effective_branch]
            if state.get("selected_doctor_id"):
                filtered_slots = [s for s in filtered_slots if s["doctor_id"] == state["selected_doctor_id"]]
            elif parsed.doctor_ids:
                filtered_slots = [s for s in filtered_slots if s["doctor_id"] in parsed.doctor_ids]

            # E01: Disambiguate when multiple doctors OR same doctor across multiple branches match!
            distinct_doc_branches = {
                (s["doctor_id"], s["branch_id"]): s for s in filtered_slots
            }
            if parsed.intent == "book" and not state.get("selected_slot_id") and len(distinct_doc_branches) > 1 and not (
                effective_branch and (state.get("selected_doctor_id") or len(parsed.doctor_ids) == 1)
            ):
                candidates = [
                    {
                        "kind": "disambiguate_doctor",
                        "doctor_id": s["doctor_id"],
                        "branch_id": s["branch_id"],
                        "slot_id": s["id"],
                        "label": f"{s['doctor_name_ar'] if locale == 'ar-EG' else s['doctor_name_en']} — {s['branch_name_ar'] if locale == 'ar-EG' else s['branch_name_en']}",
                        "amount_minor": s["amount_minor"],
                        "currency": s["currency"],
                    }
                    for s in distinct_doc_branches.values()
                ]
                opts_txt = "\n".join(
                    f"- {c['label']} ({_format_egp(int(c['amount_minor']), locale)})" for c in candidates
                )
                body = (
                    f"يوجد أكثر من طبيب/فرع مطابق لطلبك. يرجى تحديد الطبيب والفرع بدقة قبل تجهيز أي مقترح حجز:\n{opts_txt}"
                    if locale == "ar-EG"
                    else f"Multiple matching doctors or branches were found. Please select the exact doctor and branch before I prepare a booking proposal:\n{opts_txt}"
                )
                return {
                    "intent": "clarify_disambiguate",
                    "assistant_body": body,
                    "citations": [],
                    "candidates": candidates,
                    "stage_action": None,
                    "draft": {**draft, "intent": "book", "resolved_date": parsed.resolved_date, "resolved_time": parsed.resolved_time},
                    "resolved_branch_id": effective_branch,
                    "usage_events": usage_events,
                }

            # Apply explicit date/time/window filters (never inherit stale time across distinct searches)
            target_day = parsed.resolved_date or (draft.get("resolved_date") if parsed.intent == "book" else None)
            target_time = parsed.resolved_time
            if state.get("selected_slot_id"):
                exact_slots = [s for s in slots if s["id"] == state["selected_slot_id"]]
            else:
                exact_slots = list(filtered_slots)
                if target_day:
                    exact_slots = [s for s in exact_slots if s["local_day"] == target_day]
                if target_time:
                    exact_slots = [s for s in exact_slots if s["local_time"] == target_time]
                elif parsed.time_window == "afternoon":
                    exact_slots = [s for s in exact_slots if int(s["local_time"][:2]) >= 14]
                elif parsed.time_window == "evening":
                    exact_slots = [s for s in exact_slots if int(s["local_time"][:2]) >= 17]
                elif parsed.time_window == "morning":
                    exact_slots = [s for s in exact_slots if int(s["local_time"][:2]) < 12]

            # X09 explainable ranking strictly by explicit user preference
            rank_note = ""
            if effective_sort == "price":
                exact_slots.sort(key=lambda s: (s["amount_minor"], s["starts_at"]))
                rank_note = (
                    " (مرتب حسب أقل سعر كشف فعلي بدون أي توصية طبية)"
                    if locale == "ar-EG"
                    else " (ranked strictly by lowest live EGP fee; no medical suitability inferred)"
                )
            elif effective_sort == "earliest":
                exact_slots.sort(key=lambda s: (s["starts_at"], s["amount_minor"]))
                rank_note = (
                    " (مرتب حسب أقرب موعد متاح فعلياً)"
                    if locale == "ar-EG"
                    else " (ranked strictly by earliest verified slot)"
                )

            if not exact_slots:
                body = (
                    "لا توجد مواعيد متاحة تطابق اختياراتك حالياً في هذه العيادة. يمكنك اختيار وقت أو فرع آخر، أو الحجز يدوياً أو التواصل مع الاستقبال."
                    if locale == "ar-EG"
                    else "No live slots currently match those criteria in this clinic. Please pick another date/branch, use direct booking, or contact reception."
                )
                return {
                    "intent": parsed.intent,
                    "assistant_body": body,
                    "citations": [],
                    "candidates": [],
                    "stage_action": None,
                    "draft": {**draft, "branch_id": effective_branch, "pending_hour": None},
                    "resolved_branch_id": effective_branch,
                    "usage_events": usage_events,
                }

            # If booking and unambiguous single slot (or explicitly selected slot_id) and proposals are enabled -> stage!
            chosen = exact_slots[0]
            can_stage = (
                proposals_enabled
                and parsed.intent == "book"
                and (
                    state.get("selected_slot_id") is not None
                    or (len(exact_slots) == 1 and target_day is not None and target_time is not None)
                )
            )
            if can_stage:
                quote = self._build_quote_from_slot(ctx["clinic"], chosen)
                stage = {
                    "operation": "book",
                    "branch_id": chosen["branch_id"],
                    "slot_id": chosen["id"],
                    "pricing_id": chosen["pricing_id"],
                    "price_version": chosen["price_version"],
                    "policy_version": chosen["policy_version"],
                    "expected_version": 1,
                    "payload_digest": _payload_digest({
                        "op": "book",
                        "slot_id": chosen["id"],
                        "pricing_id": chosen["pricing_id"],
                        "amount_minor": chosen["amount_minor"],
                    }),
                    "quote": quote,
                }
                body = self._format_proposal_summary("book", quote, locale)
                return {
                    "intent": "book_proposal",
                    "assistant_body": body,
                    "citations": [],
                    "candidates": [],
                    "stage_action": stage,
                    "draft": {
                        "selected_slot_id": chosen["id"],
                        "resolved_date": chosen["local_day"],
                        "resolved_time": chosen["local_time"],
                        "resolved_slot_label": f"{chosen['local_day']} {chosen['local_time']} Africa/Cairo",
                        "amount_minor": chosen["amount_minor"],
                        "branch_id": chosen["branch_id"],
                    },
                    "resolved_branch_id": chosen["branch_id"],
                    "usage_events": usage_events,
                }

            # Otherwise show real timestamped slots with EGP fees & keep resolved slot in draft (E17)
            top = exact_slots[:5]
            candidates = [
                {
                    "kind": "slot",
                    "slot_id": s["id"],
                    "branch_id": s["branch_id"],
                    "doctor_id": s["doctor_id"],
                    "service_id": s["service_id"],
                    "local_day": s["local_day"],
                    "local_time": s["local_time"],
                    "starts_at": s["starts_at"],
                    "amount_minor": s["amount_minor"],
                    "currency": s["currency"],
                    "label": (
                        f"{s['doctor_name_ar']} · {s['branch_name_ar']} · {s['local_day']} {s['local_time']} Africa/Cairo · {_format_egp(int(s['amount_minor']), 'ar-EG')}"
                        if locale == "ar-EG"
                        else f"{s['doctor_name_en']} · {s['branch_name_en']} · {s['local_day']} {s['local_time']} Africa/Cairo · {_format_egp(int(s['amount_minor']), 'en-EG')}"
                    ),
                }
                for s in top
            ]
            lines = "\n".join(f"- {c['label']}" for c in candidates)
            body = (
                f"المواعيد المتاحة الفعلية بتوقيت القاهرة (Africa/Cairo){rank_note}:\n{lines}\nاختر موعداً لتجهيز مراجعة الحجز قبل التأكيد."
                if locale == "ar-EG"
                else f"Available live slots in Cairo time (Africa/Cairo){rank_note}:\n{lines}\nSelect a slot to prepare a booking review before confirmation."
            )
            return {
                "intent": parsed.intent,
                "assistant_body": body,
                "citations": [],
                "candidates": candidates,
                "stage_action": None,
                "draft": {
                    "intent": parsed.intent,
                    "branch_id": top[0]["branch_id"],
                    "selected_slot_id": top[0]["id"],
                    "resolved_date": top[0]["local_day"],
                    "resolved_time": top[0]["local_time"],
                    "resolved_slot_label": f"{top[0]['local_day']} {top[0]['local_time']} Africa/Cairo",
                    "amount_minor": top[0]["amount_minor"],
                },
                "resolved_branch_id": effective_branch,
                "usage_events": usage_events,
            }

        # 4. Reschedule / Cancel owned visit (with E01 disambiguation & server-staged proposal)
        if parsed.intent in ("reschedule", "cancel_visit"):
            owned_visits = [v for v in visits if v.get("status") == "confirmed"]
            if not owned_visits:
                body = (
                    "لا توجد لديك مواعيد مؤكدة قادمة في هذه العيادة لتعديلها أو إلغائها."
                    if locale == "ar-EG"
                    else "You have no upcoming confirmed appointments in this clinic to reschedule or cancel."
                )
                return {
                    "intent": parsed.intent,
                    "assistant_body": body,
                    "citations": [],
                    "candidates": [],
                    "stage_action": None,
                    "draft": draft,
                    "resolved_branch_id": effective_branch,
                    "usage_events": usage_events,
                }

            chosen_visit = None
            target_appt_id = state.get("selected_appointment_id") or draft.get("appointment_id")
            if target_appt_id:
                chosen_visit = next((v for v in owned_visits if v["id"] == target_appt_id), None)
            elif len(owned_visits) == 1:
                chosen_visit = owned_visits[0]

            if chosen_visit is None:
                candidates = [
                    {
                        "kind": "appointment",
                        "appointment_id": v["id"],
                        "branch_id": v["branch_id"],
                        "reference": v["public_reference"],
                        "starts_at": v["starts_at"],
                        "label": f"{v['public_reference']} · {v['starts_at']}",
                    }
                    for v in owned_visits[:5]
                ]
                body = (
                    "لديك أكثر من موعد مؤكد في هذه العيادة. يرجى اختيار الموعد المقصود أولاً."
                    if locale == "ar-EG"
                    else "You have multiple confirmed visits in this clinic. Please select which appointment first."
                )
                return {
                    "intent": "clarify_visit",
                    "assistant_body": body,
                    "citations": [],
                    "candidates": candidates,
                    "stage_action": None,
                    "draft": {**draft, "intent": parsed.intent},
                    "resolved_branch_id": effective_branch,
                    "usage_events": usage_events,
                }

            if parsed.intent == "cancel_visit":
                if not proposals_enabled:
                    body = (
                        "المساعد حالياً في وضع القراءة فقط. يمكنك إلغاء الموعد مباشرة من صفحة مواعيدي."
                        if locale == "ar-EG"
                        else "The assistant is currently in read-only mode. Please cancel directly from My Visits."
                    )
                    return {
                        "intent": "cancel_readonly",
                        "assistant_body": body,
                        "citations": [],
                        "candidates": [],
                        "stage_action": None,
                        "draft": draft,
                        "resolved_branch_id": chosen_visit["branch_id"],
                        "usage_events": usage_events,
                    }
                quote = {
                    "clinic_labels": {"ar": ctx["clinic"]["name_ar"], "en": ctx["clinic"]["name_en"]},
                    "branch_labels": chosen_visit.get("branch_labels") or {},
                    "doctor_labels": chosen_visit.get("doctor_labels") or {},
                    "service_labels": chosen_visit.get("service_labels") or {},
                    "appointment_reference": chosen_visit["public_reference"],
                    "current_starts_at": chosen_visit["starts_at"],
                    "amount_minor": int(chosen_visit.get("amount_minor") or 0),
                    "currency": chosen_visit.get("currency") or "EGP",
                    "policy_version": int(chosen_visit.get("policy_version") or 1),
                    "appointment_version": int(chosen_visit["version"]),
                }
                stage = {
                    "operation": "cancel",
                    "branch_id": chosen_visit["branch_id"],
                    "appointment_id": chosen_visit["id"],
                    "policy_version": int(chosen_visit.get("policy_version") or 1),
                    "expected_version": 1,
                    "payload_digest": _payload_digest({
                        "op": "cancel",
                        "appointment_id": chosen_visit["id"],
                        "version": chosen_visit["version"],
                    }),
                    "quote": quote,
                }
                return {
                    "intent": "cancel_proposal",
                    "assistant_body": self._format_proposal_summary("cancel", quote, locale),
                    "citations": [],
                    "candidates": [],
                    "stage_action": stage,
                    "draft": {"appointment_id": chosen_visit["id"], "branch_id": chosen_visit["branch_id"]},
                    "resolved_branch_id": chosen_visit["branch_id"],
                    "usage_events": usage_events,
                }

            # Reschedule: target slot must be in the SAME clinic & branch as owned appointment (Feature 009 atomic move)
            same_branch_slots = [
                s for s in slots
                if s["branch_id"] == chosen_visit["branch_id"]
                and s["id"] != chosen_visit["slot_id"]
            ]
            if state.get("selected_slot_id"):
                target_slots = [s for s in same_branch_slots if s["id"] == state["selected_slot_id"]]
            else:
                target_slots = list(same_branch_slots)
                if parsed.doctor_ids:
                    target_slots = [s for s in target_slots if s["doctor_id"] in parsed.doctor_ids]
                if parsed.resolved_date:
                    target_slots = [s for s in target_slots if s["local_day"] == parsed.resolved_date]
                if parsed.resolved_time:
                    target_slots = [s for s in target_slots if s["local_time"] == parsed.resolved_time]

            # Disambiguate same-name doctors before staging a move (E01 / US2!)
            distinct_docs = {s["doctor_id"]: s for s in target_slots}
            if not state.get("selected_slot_id") and len(distinct_docs) > 1:
                candidates = [
                    {
                        "kind": "disambiguate_doctor",
                        "doctor_id": s["doctor_id"],
                        "branch_id": s["branch_id"],
                        "slot_id": s["id"],
                        "label": f"{s['doctor_name_ar'] if locale == 'ar-EG' else s['doctor_name_en']} · {s['local_day']} {s['local_time']} Africa/Cairo",
                        "amount_minor": s["amount_minor"],
                        "currency": s["currency"],
                    }
                    for s in distinct_docs.values()
                ]
                body = (
                    "يوجد أكثر من طبيب مطابق لنقل الموعد. يرجى اختيار الطبيب والموعد الجديد بدقة أولاً."
                    if locale == "ar-EG"
                    else "Multiple matching doctors were found for rescheduling. Please choose the exact doctor and destination slot first."
                )
                return {
                    "intent": "clarify_disambiguate",
                    "assistant_body": body,
                    "citations": [],
                    "candidates": candidates,
                    "stage_action": None,
                    "draft": {"intent": "reschedule", "appointment_id": chosen_visit["id"], "branch_id": chosen_visit["branch_id"]},
                    "resolved_branch_id": chosen_visit["branch_id"],
                    "usage_events": usage_events,
                }

            if not target_slots:
                body = (
                    "لم يتم العثور على موعد بديل متاح في نفس الفرع. يمكنك اختيار وقت آخر أو الحجز في فرع آخر كموعد منفصل."
                    if locale == "ar-EG"
                    else "No available destination slot matched in this branch. Please choose another time, or book a separate visit for another branch."
                )
                return {
                    "intent": "reschedule",
                    "assistant_body": body,
                    "citations": [],
                    "candidates": [],
                    "stage_action": None,
                    "draft": {"intent": "reschedule", "appointment_id": chosen_visit["id"], "branch_id": chosen_visit["branch_id"]},
                    "resolved_branch_id": chosen_visit["branch_id"],
                    "usage_events": usage_events,
                }

            dest = target_slots[0]
            if not proposals_enabled:
                body = (
                    f"الموعد البديل المتاح هو {dest['local_day']} {dest['local_time']} Africa/Cairo ({_format_egp(int(dest['amount_minor']), locale)}). "
                    "المساعد في وضع القراءة فقط؛ يمكنك التعديل مباشرة من صفحة مواعيدي."
                    if locale == "ar-EG"
                    else f"Available destination slot: {dest['local_day']} {dest['local_time']} Africa/Cairo ({_format_egp(int(dest['amount_minor']), locale)}). "
                    "The assistant is in read-only mode; please move directly from My Visits."
                )
                return {
                    "intent": "reschedule_readonly",
                    "assistant_body": body,
                    "citations": [],
                    "candidates": [],
                    "stage_action": None,
                    "draft": draft,
                    "resolved_branch_id": chosen_visit["branch_id"],
                    "usage_events": usage_events,
                }

            quote = self._build_quote_from_slot(ctx["clinic"], dest)
            quote.update({
                "appointment_reference": chosen_visit["public_reference"],
                "current_starts_at": chosen_visit["starts_at"],
                "appointment_version": int(chosen_visit["version"]),
            })
            stage = {
                "operation": "reschedule",
                "branch_id": chosen_visit["branch_id"],
                "appointment_id": chosen_visit["id"],
                "slot_id": dest["id"],
                "pricing_id": dest["pricing_id"],
                "price_version": dest["price_version"],
                "policy_version": dest["policy_version"],
                "expected_version": 1,
                "payload_digest": _payload_digest({
                    "op": "reschedule",
                    "appointment_id": chosen_visit["id"],
                    "slot_id": dest["id"],
                    "pricing_id": dest["pricing_id"],
                    "amount_minor": dest["amount_minor"],
                }),
                "quote": quote,
            }
            return {
                "intent": "reschedule_proposal",
                "assistant_body": self._format_proposal_summary("reschedule", quote, locale),
                "citations": [],
                "candidates": [],
                "stage_action": stage,
                "draft": {"appointment_id": chosen_visit["id"], "selected_slot_id": dest["id"], "branch_id": chosen_visit["branch_id"]},
                "resolved_branch_id": chosen_visit["branch_id"],
                "usage_events": usage_events,
            }

        # 5. Scoped approved FAQ / Policy RAG (E13 / E18 — abstain truthfully on unsupported/withdrawn/conflicting)
        match, reason = _query_rag()
        if match is not None:
            citation = {
                "source_key": match.source_key,
                "title": match.title,
                "revision": match.revision,
                "published_at": match.published_at,
            }
            src_line = (
                f"\nالمصدر المعتمد: {match.title} (إصدار {match.revision})"
                if locale == "ar-EG"
                else f"\nApproved source: {match.title} (rev {match.revision})"
            )
            return {
                "intent": "faq",
                "assistant_body": f"{match.body}{src_line}",
                "citations": [citation],
                "candidates": [],
                "stage_action": None,
                "draft": draft,
                "resolved_branch_id": effective_branch,
                "usage_events": usage_events,
            }

        # Truthful abstention with approved clinic contact & human escalation offer (never invent facts!)
        phone = contact.get("phone") or "+20200000000"
        body = (
            f"لا تتوفر لدي معلومة معتمدة من العيادة للإجابة على هذا السؤال بدقة ({reason}). "
            f"يمكنك طلب التحويل لموظف الاستقبال أو الاتصال مباشرة بالعيادة على {phone}."
            if locale == "ar-EG"
            else f"I do not have an approved clinic source to answer that reliably ({reason}). "
            f"You can request clinic staff handoff or call the clinic directly at {phone}."
        )
        return {
            "intent": "abstain",
            "assistant_body": body,
            "citations": [],
            "candidates": [],
            "stage_action": None,
            "draft": draft,
            "resolved_branch_id": effective_branch,
            "usage_events": usage_events,
        }

    def _build_quote_from_slot(self, clinic: dict[str, Any], slot: dict[str, Any]) -> dict[str, Any]:
        return {
            "clinic_labels": {"ar": clinic["name_ar"], "en": clinic["name_en"]},
            "branch_labels": {"ar": slot["branch_name_ar"], "en": slot["branch_name_en"]},
            "doctor_labels": {"ar": slot["doctor_name_ar"], "en": slot["doctor_name_en"]},
            "service_labels": slot.get("service_labels") or {},
            "doctor_id": slot["doctor_id"],
            "service_id": slot["service_id"],
            "slot_version": int(slot["slot_version"]),
            "starts_at": slot["starts_at"],
            "ends_at": slot["ends_at"],
            "local_day": slot["local_day"],
            "local_time": slot["local_time"],
            "tz": slot["tz"],
            "pricing_id": slot["pricing_id"],
            "price_version": int(slot["price_version"]),
            "amount_minor": int(slot["amount_minor"]),
            "currency": slot["currency"],
            "policy_version": int(slot["policy_version"]),
        }

    def _format_proposal_short(self, operation: str, quote: dict[str, Any], locale: str) -> str:
        doc = (quote.get("doctor_labels") or {}).get("ar" if locale == "ar-EG" else "en", "")
        br = (quote.get("branch_labels") or {}).get("ar" if locale == "ar-EG" else "en", "")
        fee = _format_egp(int(quote.get("amount_minor") or 0), locale)
        if operation == "cancel":
            ref = quote.get("appointment_reference", "")
            return f"إلغاء الحجز {ref}" if locale == "ar-EG" else f"Cancel booking {ref}"
        when = f"{quote.get('local_day', '')} {quote.get('local_time', '')} Africa/Cairo"
        if operation == "reschedule":
            ref = quote.get("appointment_reference", "")
            return (
                f"نقل الحجز {ref} إلى {when} مع {doc} ({br}) — {fee}"
                if locale == "ar-EG"
                else f"Move {ref} to {when} with {doc} ({br}) — {fee}"
            )
        return (
            f"حجز مع {doc} ({br}) يوم {when} — {fee}"
            if locale == "ar-EG"
            else f"Book with {doc} ({br}) on {when} — {fee}"
        )

    def _format_proposal_summary(self, operation: str, quote: dict[str, Any], locale: str) -> str:
        short = self._format_proposal_short(operation, quote, locale)
        if locale == "ar-EG":
            return (
                f"مقترح جاهز للمراجعة: {short}. "
                "لم يتم تنفيذ أي تغيير على الموعد بعد، وهذا المقترح لا يحجز الوقت تلقائياً وينتهي خلال 5 دقائق. "
                "اضغط تأكيد أو رفض للمتابعة."
            )
        return (
            f"Proposal ready for your review: {short}. "
            "No appointment change has been made yet; this proposal does not reserve the slot and expires within 5 minutes. "
            "Click Confirm or Decline to proceed."
        )


__all__ = ["GroundedReceptionOrchestrator", "ReceptionState"]
