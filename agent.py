import json
import logging
import os
import re
from pathlib import Path
from datetime import datetime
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
from support.pending_actions import ALLOWED_DOCTORS, build_prepare_tool, get_pending_action, format_pending_action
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


def _explicit_doctors(query: str) -> tuple[str, ...]:
    text = query.casefold()
    full = tuple(sorted(name for name in ALLOWED_DOCTORS if re.search(r"\b" + re.escape(name) + r"\b", text)))
    if full:
        return full
    return tuple(sorted(name for name in ALLOWED_DOCTORS if re.search(r"\b" + re.escape(name.split()[-1]) + r"\b", text)))


def _explicit_slots(query: str) -> tuple[str, ...]:
    normalized = query.lower().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789"))
    normalized = re.sub(r"[\u064b-\u065f]", "", normalized)
    pairs = re.findall(r"(?<!\d)(\d{1,2}[-/]\d{1,2}[-/]\d{4})\s*(?:at\s+|الساعة\s*|ساعه\s*)?(\d{1,2}:\d{2})\s*(am|pm|صباحا|مساء|ص|م)?", normalized)
    slots = []
    for date, time, marker in pairs:
        try:
            value = datetime.strptime(date.replace("/", "-") + " " + time, "%d-%m-%Y %H:%M")
            if marker:
                if not 1 <= value.hour <= 12:
                    continue
                value = value.replace(hour=value.hour % 12 + (12 if marker in {"pm", "مساء", "م"} else 0))
            slots.append(value.strftime("%d-%m-%Y %H:%M"))
        except ValueError:
            continue
    return tuple(slots)


def _clarification_for_incomplete_appointment(intent: str, query: str) -> str | None:
    """Prevent incomplete appointment requests from reaching mutation-capable agents."""
    if intent not in {"book", "cancel", "reschedule"}:
        return None

    normalized = query.lower().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789"))
    has_provider = bool(re.search(r"\b(?:dr\.?|doctor|specialist)\s+\w+|\bwith\s+\w+|(?:دكتور[ة]?|الطبيب|طبيب|د\.)\s*\w+", normalized))
    date_references = re.findall(r"(?<!\d)\d{1,2}[-/]\d{1,2}[-/]\d{4}(?!\d)", normalized)
    time_references = re.findall(r"\b\d{1,2}(?::\d{2})?\s*(?:am|pm|صباحا|مساء|ص|م)\b|\b\d{1,2}:\d{2}\b", normalized)
    required = 2 if intent == "reschedule" else 1
    if not has_provider or len(_explicit_doctors(query)) != 1 or len(date_references) != required or len(time_references) != required or len(_explicit_slots(query)) != required:
        if _is_arabic(query):
            return ("لتعديل الموعد، اذكر الطبيب والموعد الحالي والجديد بالتاريخ الكامل (اليوم والشهر والسنة) والوقت." if required == 2
                    else "اذكر اسم الطبيب وتاريخ الموعد الكامل (اليوم والشهر والسنة) والوقت من فضلك.")
        if required == 2:
            return "To reschedule, please provide the doctor, your current appointment date and time, and the new date and time."
        action = "cancel" if intent == "cancel" else "book"
        return f"To {action} an appointment, please provide the doctor (or specialty) and the appointment date and time, including the year."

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

        update = {
            "intent": intent,
            "query": query,
            "current_reasoning": reasoning,
        }
        clarification = _clarification_for_incomplete_appointment(intent, query)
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
