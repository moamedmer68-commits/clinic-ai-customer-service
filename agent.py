import json
import logging
import os
import re
from pathlib import Path
from datetime import date, datetime, timedelta
from typing import Any, Literal
from langgraph.types import Command
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict, Annotated
from langchain_core.prompts.chat import ChatPromptTemplate
from langgraph.graph import START, StateGraph, END
from langgraph.prebuilt import create_react_agent
from langchain_core.messages import AIMessage, HumanMessage
from prompt_library.prompt import system_prompt
from utils.llms import LLMModel
from toolkit.toolkits import *
from knowledge_base import retrieve_semantic_faq
from support.pending_actions import ALLOWED_DOCTORS, DOCTOR_ALIASES, build_prepare_tool, get_pending_action, format_pending_action
from support.handoff import (
    HandoffError,
    create_handoff_case,
    detect_escalation_trigger,
    format_handoff_failure,
    format_handoff_response,
)

logger = logging.getLogger(__name__)

from pydantic import BaseModel


class Router(BaseModel):
    """The supervisor's semantic classification of the latest patient request."""

    intent: Literal["faq", "availability", "book", "cancel", "reschedule", "fallback"]
    reasoning: str

class AgentState(TypedDict):
    messages: Annotated[list[Any], add_messages]
    id_number: int
    next: str
    query: str
    current_reasoning: str
    intent: str
    escalation_case_id: str
    escalation_status: str
    escalation_trigger: str
    thread_ref: str


INTENT_DESTINATIONS = {
    "faq": "faq_node",
    "availability": "information_node",
    "book": "booking_node",
    "cancel": "booking_node",
    "reschedule": "booking_node",
}

FALLBACK_CLARIFICATION = (
    "I can help with clinic FAQs, doctor availability, and booking, cancelling, or "
    "rescheduling an appointment. Which of those would you like to do?"
)


def _is_arabic(query: str) -> bool:
    return bool(re.search(r"[\u0600-\u06ff]", query))


def _fallback(query: str) -> str:
    if _is_arabic(query):
        return "أقدر أساعدك في معلومات العيادة ومواعيد الأطباء والحجز والإلغاء والتعديل. كيف أساعدك؟"
    return FALLBACK_CLARIFICATION


def _medical_request(query: str) -> bool:
    return bool(re.search(r"\b(?:diagnose|diagnosis|symptoms?|pain|swollen|bleeding|infection|medicine|medication|dosage|treatment)\b|تشخيص|شخصلي|جرعة|دواء|علاج|وجع|ألم|نزيف|تورم|التهاب", query, re.I))


def _model_messages(state: AgentState) -> list[Any]:
    # Only model-bound text is redacted; application identity stays server-side.
    patient_id = str(state.get("id_number", ""))
    messages = []
    for message in state.get("messages", []):
        if patient_id and isinstance(getattr(message, "content", None), str):
            message = message.model_copy(update={"content": re.sub(r"(?<!\d)" + re.escape(patient_id) + r"(?!\d)", "[REDACTED_ID]", message.content)})
        messages.append(message)
    return messages


_ARABIC_WEEKDAYS = {
    "الاثنين": 0, "الاتنين": 0,
    "الثلاثاء": 1, "التلات": 1,
    "الاربعاء": 2, "الاربع": 2,
    "الخميس": 3,
    "الجمعه": 4,
    "السبت": 5,
    "الاحد": 6, "الحد": 6,
}
_ENGLISH_WEEKDAYS = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}
_COMPLETED_OUTCOME_MARKERS = (
    "Confirmed and completed:",
    "تم التأكيد والتنفيذ:",
    "was cancelled.",
    "تم رفض الإجراء المعلق",
)


def _normalize_text(value: str) -> str:
    text = value.casefold().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789"))
    text = re.sub(r"[\u064b-\u065f\u0640]", "", text)
    text = text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    return " ".join(text.split())


def _explicit_doctors(query: str) -> tuple[str, ...]:
    text = query.casefold()
    norm = _normalize_text(query)
    full = set(name for name in ALLOWED_DOCTORS if re.search(r"\b" + re.escape(name) + r"\b", text))
    for canonical, aliases in DOCTOR_ALIASES.items():
        for alias in aliases:
            if _normalize_text(alias) in norm:
                full.add(canonical)
    if full:
        return tuple(sorted(full))
    return tuple(sorted(name for name in ALLOWED_DOCTORS if re.search(r"\b" + re.escape(name.split()[-1]) + r"\b", text)))


def _parse_time_parts(hour_minute: str, marker: str) -> tuple[int, int] | None:
    if ":" in hour_minute:
        hour_s, minute_s = hour_minute.split(":", 1)
    else:
        hour_s, minute_s = hour_minute, "00"
    try:
        hour, minute = int(hour_s), int(minute_s)
    except ValueError:
        return None
    if not 0 <= minute <= 59:
        return None
    if marker:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if marker in {"pm", "مساء", "م"} else 0)
    elif not 0 <= hour <= 23:
        return None
    return hour, minute


def _next_weekday(base: date, target_weekday: int) -> date:
    days_ahead = (target_weekday - base.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    return base + timedelta(days=days_ahead)


def _explicit_slots(query: str, *, reference_date: date | None = None) -> tuple[str, ...]:
    ref = reference_date or datetime.now().date()
    normalized = _normalize_text(query)
    matches: list[tuple[int, str]] = []
    occupied_spans: list[tuple[int, int]] = []

    def _overlaps(start: int, end: int) -> bool:
        return any(not (end <= s or start >= e) for s, e in occupied_spans)

    # 1. Explicit numeric dates (DD-MM-YYYY or DD/MM/YYYY + time)
    numeric_pattern = re.compile(
        r"(?<!\d)(\d{1,2}[-/]\d{1,2}[-/]\d{4})\s*(?:at\s+|الساعه\s*|ساعه\s*)?(\d{1,2}:\d{2})\s*(am|pm|صباحا|مساء|ص|م)?"
    )
    for m in numeric_pattern.finditer(normalized):
        date_str, time_str, marker = m.groups()
        try:
            value = datetime.strptime(date_str.replace("/", "-") + " " + time_str, "%d-%m-%Y %H:%M")
            if marker:
                if not 1 <= value.hour <= 12:
                    continue
                value = value.replace(hour=value.hour % 12 + (12 if marker in {"pm", "مساء", "م"} else 0))
            matches.append((m.start(), value.strftime("%d-%m-%Y %H:%M")))
            occupied_spans.append((m.start(), m.end()))
        except ValueError:
            continue

    # 2. Relative date expressions paired with an explicit time
    rel_date_specs: list[tuple[str, date]] = [
        (r"day\s+after\s+tomorrow", ref + timedelta(days=2)),
        (r"tomorrow", ref + timedelta(days=1)),
        (r"today", ref),
        (r"بعد\s+بكره|بعد\s+غد", ref + timedelta(days=2)),
        (r"بكره|غدا", ref + timedelta(days=1)),
        (r"اليوم|النهارده", ref),
    ]
    for name, wd in _ENGLISH_WEEKDAYS.items():
        rel_date_specs.append((rf"next\s+{name}", _next_weekday(ref, wd)))
    for name, wd in _ARABIC_WEEKDAYS.items():
        rel_date_specs.append((rf"(?:يوم\s+)?{name}\s+(?:القادم|الجاي)", _next_weekday(ref, wd)))

    time_part = r"(?:\s*(?:at|الساعه|ساعه))?\s*(\d{1,2}(?::\d{2})?)\s*(am|pm|صباحا|مساء|ص|م)?"
    for date_pat, target_day in rel_date_specs:
        rel_pattern = re.compile(rf"(?<!\w)(?:{date_pat}){time_part}(?!\w)")
        for m in rel_pattern.finditer(normalized):
            if _overlaps(m.start(), m.end()):
                continue
            time_str, marker = m.groups()
            # Require either HH:MM or an explicit am/pm/صباحا/مساء marker so bare numbers aren't misread as hours.
            if ":" not in time_str and not marker:
                continue
            parsed_time = _parse_time_parts(time_str, marker or "")
            if parsed_time is None:
                continue
            hour, minute = parsed_time
            value = datetime(target_day.year, target_day.month, target_day.day, hour, minute)
            matches.append((m.start(), value.strftime("%d-%m-%Y %H:%M")))
            occupied_spans.append((m.start(), m.end()))

    matches.sort(key=lambda item: item[0])
    return tuple(slot for _, slot in matches)


def _appointment_context_text(messages: list[Any], intent: str, *, reference_date: date | None = None) -> str:
    """Combine up to the last 3 trailing human turns since the last completed booking action.

    If the latest message alone already specifies the required doctor and slot(s),
    use only the latest message so earlier unrelated details do not collide.
    """
    latest = _latest_human_query(messages)
    required = 2 if intent == "reschedule" else 1
    if len(_explicit_doctors(latest)) == 1 and len(_explicit_slots(latest, reference_date=reference_date)) == required:
        return latest

    trailing: list[str] = []
    for message in reversed(messages):
        if isinstance(message, AIMessage) and getattr(message, "name", None) == "booking_node":
            content = getattr(message, "content", "")
            if isinstance(content, str) and any(marker in content for marker in _COMPLETED_OUTCOME_MARKERS):
                break
            continue
        if isinstance(message, HumanMessage):
            content = message.content
        elif isinstance(message, dict) and message.get("role") in {"user", "human"}:
            content = message.get("content", "")
        elif getattr(message, "type", None) in {"human", "user"}:
            content = getattr(message, "content", "")
        else:
            continue
        if isinstance(content, str) and content.strip():
            trailing.append(content.strip())
            if len(trailing) >= 3:
                break
    trailing.reverse()
    return "\n".join(trailing) if trailing else latest


def _clarification_for_incomplete_appointment(intent: str, query: str, *, reference_date: date | None = None) -> str | None:
    """Prevent incomplete appointment requests from reaching mutation-capable agents."""
    if intent not in {"book", "cancel", "reschedule"}:
        return None

    required = 2 if intent == "reschedule" else 1
    doctors = _explicit_doctors(query)
    slots = _explicit_slots(query, reference_date=reference_date)
    if len(doctors) != 1 or len(slots) != required:
        if _is_arabic(query):
            return ("لتعديل الموعد، اذكر الطبيب والموعد الحالي والجديد بالتاريخ الكامل (أو يوم نسبي مثل بكرة) والوقت." if required == 2
                    else "اذكر اسم الطبيب وتاريخ الموعد (مثل DD-MM-YYYY أو بكرة) والوقت من فضلك.")
        if required == 2:
            return "To reschedule, please provide the doctor, your current appointment date and time, and the new date and time."
        action = "cancel" if intent == "cancel" else "book"
        return f"To {action} an appointment, please provide the doctor and the appointment date and time."

    return None


def _latest_human_query(messages: list[Any]) -> str:
    """Return the newest patient message from a persisted LangGraph history."""
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            content = message.content
        elif isinstance(message, dict) and message.get("role") in {"user", "human"}:
            content = message.get("content", "")
        elif getattr(message, "type", None) in {"human", "user"}:
            content = getattr(message, "content", "")
        else:
            continue
        if isinstance(content, str) and content.strip():
            return content.strip()
    return ""


def _last_message_is_worker_response(messages: list[Any]) -> bool:
    if not messages:
        return False
    last_message = messages[-1]
    return isinstance(last_message, AIMessage) and getattr(last_message, "name", None) in {"faq_node", "information_node", "booking_node", "escalation_node"}


def _escalate(messages: list[Any], trigger: str, thread_ref: str | None = None, query: str = "") -> tuple[dict[str, str] | None, str]:
    arabic = _is_arabic(query or _latest_human_query(messages))
    try:
        case = create_handoff_case(messages, trigger, thread_ref=thread_ref)
    except HandoffError as exc:
        logger.error("Human handoff persistence failed: %s", type(exc).__name__)
        return None, format_handoff_failure(arabic)
    logger.info("Human handoff case created with status %s", case["status"])
    return case, format_handoff_response(case, arabic)


class DoctorAppointmentAgent:
    def __init__(self, llm_model=None):
        self.llm_model = llm_model or LLMModel().get_model()
    
    def supervisor_node(self, state: AgentState) -> Command[Literal['faq_node', 'information_node', 'booking_node', '__end__']]:
        logger.debug("Supervisor evaluating request")
        
        # Each worker response returns here. End that execution rather than allowing
        # the supervisor to invoke the same worker repeatedly. A subsequent human
        # message in the persisted thread starts a new routing decision.
        if _last_message_is_worker_response(state["messages"]):
            return Command(goto=END, update={"next": END})

        query = _latest_human_query(state["messages"])
        if not query:
            return Command(
                goto=END,
                update={
                    "next": END,
                    "intent": "fallback",
                    "current_reasoning": "No patient request was available to route.",
                    "messages": [AIMessage(content=_fallback(query), name="supervisor")],
                },
            )

        escalation_trigger = detect_escalation_trigger(query)
        if escalation_trigger:
            case, response_text = _escalate(state["messages"], escalation_trigger, state.get("thread_ref"), query)
            if escalation_trigger == "sensitive_medical_request":
                response_text = (("لو عندك صعوبة في التنفس أو نزيف شديد، اطلب الطوارئ فورًا. لا تنتظر رد الدعم. " if _is_arabic(query)
                                  else "If you have trouble breathing or severe bleeding, seek emergency care now. Do not wait for support. ") + response_text)
            update = {
                "next": END,
                "intent": "escalation",
                "query": query,
                "current_reasoning": f"Escalation triggered by {escalation_trigger}.",
                "escalation_case_id": case["case_id"] if case else "",
                "escalation_status": case["status"] if case else "failed",
                "escalation_trigger": escalation_trigger,
                "messages": [AIMessage(content=response_text, name="escalation_node")],
            }
            return Command(goto=END, update=update)

        messages = [
            {"role": "system", "content": system_prompt},
        ] + _model_messages(state)

        response = self.llm_model.with_structured_output(Router).invoke(messages)
        route = Router.model_validate(response)
        intent = route.intent
        reasoning = route.reasoning
        goto = INTENT_DESTINATIONS.get(intent)
        logger.info("Supervisor classified request as %s", intent)

        appointment_context = _appointment_context_text(state["messages"], intent)
        update = {
            "intent": intent,
            "query": appointment_context if intent in {"book", "cancel", "reschedule"} else query,
            "current_reasoning": reasoning,
        }
        clarification = _clarification_for_incomplete_appointment(intent, appointment_context)
        if clarification:
            logger.info("Supervisor requested appointment details before routing")
            update.update({
                "next": END,
                "messages": [AIMessage(content=clarification, name="supervisor")],
            })
            return Command(goto=END, update=update)
        if goto is None:
            update.update({
                "next": END,
                "messages": [AIMessage(content=_fallback(query), name="supervisor")],
            })
            return Command(goto=END, update=update)

        update["next"] = goto
        return Command(goto=goto, update=update)

    def faq_node(self, state: AgentState) -> Command[Literal["supervisor"]]:
        """Answer clinic FAQs only when supported by configured clinic content."""
        query = (state.get("query") or _latest_human_query(state.get("messages", []))).strip()
        if _medical_request(query):
            case, response_text = _escalate(state.get("messages", []), "medical_advice_request", state.get("thread_ref"), query)
            if case:
                answer = (
                    "I can share clinic service information, but I can’t diagnose symptoms or recommend treatment. "
                    "For this sensitive request, I’ve escalated the case to the clinic support queue. "
                    f"Your case ID is {case['case_id']}. The current status is pending human review. "
                    "I have not received a human response yet."
                )
                if _is_arabic(query):
                    answer = "لا أستطيع تشخيص الأعراض أو وصف علاج. " + response_text
                escalation_update = {
                    "escalation_case_id": case["case_id"],
                    "escalation_status": case["status"],
                    "escalation_trigger": "medical_advice_request",
                    "next": "escalation_node",
                }
                return Command(
                    update={"messages": [AIMessage(content=answer, name="escalation_node")], **escalation_update},
                    goto="supervisor",
                )
            answer = (
                "I can share clinic service information, but I can’t diagnose symptoms or recommend treatment. "
                "No human-support case was created. Please contact a qualified healthcare professional for medical advice."
            )
            if _is_arabic(query):
                answer = "لا أستطيع تشخيص الأعراض أو وصف علاج. تواصل مع طبيب مؤهل؛ لم يتم تسجيل طلب دعم."
        else:
            default_faq_path = Path(__file__).resolve().parent / "data" / "clinic_faq.json"
            faq_path = Path(os.getenv("CLINIC_FAQ_PATH", str(default_faq_path))).expanduser()
            try:
                match = retrieve_semantic_faq(
                    query,
                    source_path=faq_path,
                    index_dir=Path(os.getenv("FAQ_RAG_INDEX_PATH", str(faq_path.parent / "faq_index_gemini"))),
                )
            except Exception as exc:
                logger.warning("Semantic FAQ retrieval failed; requesting human support: %s", type(exc).__name__)
                match = None
                trigger = "faq_retrieval_error"
                case, response_text = _escalate(state.get("messages", []), trigger, state.get("thread_ref"), query)
                return Command(
                    update={
                        "messages": [AIMessage(content=response_text, name="escalation_node")],
                        "escalation_case_id": case["case_id"] if case else "",
                        "escalation_status": case["status"] if case else "failed",
                        "escalation_trigger": trigger,
                        "next": "escalation_node",
                    },
                    goto="supervisor",
                )
            if match and match.source_id:
                answer = f"{match.answer}\n\n{'المصدر' if _is_arabic(query) else 'Source'}: {match.source_id}"
            elif match:
                answer = match.answer
            else:
                trigger = "unresolved_faq"
                case, response_text = _escalate(state.get("messages", []), trigger, state.get("thread_ref"), query)
                return Command(
                    update={
                        "messages": [AIMessage(content=response_text, name="escalation_node")],
                        "escalation_case_id": case["case_id"] if case else "",
                        "escalation_status": case["status"] if case else "failed",
                        "escalation_trigger": trigger,
                        "next": "escalation_node",
                    },
                    goto="supervisor",
                )
        return Command(update={"messages": [AIMessage(content=answer, name="faq_node")]}, goto="supervisor")

    def information_node(self, state: AgentState) -> Command[Literal['supervisor']]:
        logger.info("Information agent invoked")
    
        system_prompt = "You are specialized agent to provide information related to availability of doctors or any FAQs related to hospital based on the query. You have access to the tool.\n Make sure to ask user politely if you need any further information to execute the tool.\n Do not assume a year: use the date supplied by the patient, and ask for a complete date when it is needed but missing.\n Reply in the language of the latest patient message. Never infer clinic facts or provide medical advice."
        
        system_prompt = ChatPromptTemplate.from_messages(
                [
                    (
                        "system",
                        system_prompt
                    ),
                    (
                        "placeholder", 
                        "{messages}"
                    ),
                ]
            )
        
        information_agent = create_react_agent(model=self.llm_model,tools=[check_availability_by_doctor,check_availability_by_specialization] ,prompt=system_prompt)
        
        result = information_agent.invoke({"messages": _model_messages(state), "query": state.get("query", "")})
        
        return Command(
            update={
                "messages": [
                    AIMessage(content=result["messages"][-1].content, name="information_node")
                ]
            },
            goto="supervisor",
        )

    def booking_node(self, state: AgentState) -> Command[Literal['supervisor']]:
        logger.info("Booking agent invoked")
    
        system_prompt = """You are the clinic appointment specialist. Use only the supplied appointment tools.
Required information: exact doctor name and complete date and time. Patient identity is handled only by the server. Reply in the latest patient language.
Ask a clarification question before calling a tool if any required detail is missing or ambiguous. Never infer a year.
You have read-only availability tools and prepare_appointment_change. You do NOT have direct booking, cancellation, or rescheduling tools.
When the patient requests a fully specified mutation, call prepare_appointment_change with the exact details. This only stores a pending proposal; it does not change the appointment schedule.
Clearly restate the exact action and details from the tool result, then ask the patient to reply with a separate, exact YES to confirm or NO to decline. Never claim a mutation happened merely because it was prepared or because the user said yes before a pending action existed.
The API alone executes the stored pending action after an exact confirmation in the same patient/session thread. Do not invent tool results or claim success before the API reports it.
Never ask for or expose the patient's ID."""
        
        system_prompt = ChatPromptTemplate.from_messages(
                [
                    (
                        "system",
                        system_prompt
                    ),
                    (
                        "placeholder", 
                        "{messages}"
                    ),
                ]
            )
        prepare_tool = build_prepare_tool(state.get("thread_ref", ""), state.get("intent"), _explicit_slots(state.get("query", "")), _explicit_doctors(state.get("query", "")))
        booking_agent = create_react_agent(model=self.llm_model,tools=[check_availability_by_doctor, check_availability_by_specialization, prepare_tool],prompt=system_prompt)

        result = booking_agent.invoke({"messages": _model_messages(state), "query": state.get("query", "")})
        pending = get_pending_action(state["thread_ref"]) if state.get("thread_ref") else None
        query = state.get("query", "")
        arabic = _is_arabic(query)
        if pending:
            label = format_pending_action(pending, arabic)
            answer = (f"الإجراء المقترح: {label}. لم يتم تغيير أي موعد. أرسل نعم للتأكيد أو لا للرفض." if arabic
                      else f"Proposed action: {label}. No appointment change has been made. Reply YES to confirm or NO to decline.")
        else:
            # Never display an unverified model claim of successful appointment mutation.
            answer = ("لم يتم تجهيز أو تنفيذ أي تغيير. اذكر اسم الطبيب والتاريخ الكامل والوقت المطلوب." if arabic
                      else "No appointment change was prepared or made. Please provide the exact doctor, full date and time.")
        
        return Command(
            update={
                "messages": [
                    AIMessage(content=answer, name="booking_node")
                ]
            },
            goto="supervisor",
        )

    def workflow(self, checkpointer=None):
        self.graph = StateGraph(AgentState)
        self.graph.add_node("supervisor", self.supervisor_node)
        self.graph.add_node("faq_node", self.faq_node)
        self.graph.add_node("information_node", self.information_node)
        self.graph.add_node("booking_node", self.booking_node)
        self.graph.add_edge(START, "supervisor")
        self.app = self.graph.compile(checkpointer=checkpointer)
        return self.app
