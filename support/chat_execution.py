"""Deterministic pending-action confirmation and LangGraph turn execution service."""
from __future__ import annotations

import logging
from typing import Any, Callable

from langchain_core.messages import AIMessage, HumanMessage

from agent import _escalate, _is_arabic
from support.handoff import detect_escalation_trigger
from support.pending_actions import (
    cancel_pending_action,
    claim_pending_action,
    classify_confirmation,
    finish_pending_action,
    format_pending_action,
    get_pending_action,
)

logger = logging.getLogger(__name__)

SUCCESS_RESULTS = {
    "book": "Successfully done",
    "cancel": "Successfully cancelled",
    "reschedule": "Successfully rescheduled for the desired time",
}


class GraphUnavailableError(RuntimeError):
    """Raised when a non-emergency turn cannot run because the agent graph is unavailable."""


def record_pending_turn(graph: Any, config: dict[str, Any], user_text: str, answer: str) -> dict[str, Any]:
    """Persist the confirmation turn in the existing conversation checkpoint."""
    try:
        graph.update_state(
            config,
            {
                "messages": [
                    HumanMessage(content=user_text),
                    AIMessage(content=answer, name="booking_node"),
                ],
                "next": "",
                "query": user_text,
                "current_reasoning": "Appointment mutation handled by deterministic confirmation service.",
                "escalation_case_id": "",
                "escalation_status": "",
                "escalation_trigger": "",
            },
        )
        snapshot = graph.get_state(config)
        values = getattr(snapshot, "values", None)
        if isinstance(values, dict):
            return values
    except Exception:
        # A successful appointment write must not be re-executed just because
        # persisting the displayed response failed. The action has already been
        # claimed and finalized in the pending-action database.
        logger.error("Could not persist deterministic confirmation turn")
    return {
        "messages": [
            HumanMessage(content=user_text),
            AIMessage(content=answer, name="booking_node"),
        ],
        "escalation_status": "",
    }


def _handle_pending_confirmation(
    *,
    thread_id: str,
    pending: dict[str, Any],
    decision: str,
    arabic: bool,
    patient_id: int,
    request_id: str,
    perform_action: Callable[[dict[str, Any], int], str],
) -> str:
    if decision == "affirmative":
        claimed = claim_pending_action(thread_id)
        if claimed is None:
            return (
                "لا يوجد إجراء معلق للتأكيد. لم يتم تغيير أي موعد."
                if arabic
                else "No pending appointment action is available to confirm. No appointment change was made."
            )
        try:
            outcome = perform_action(claimed, patient_id)
            success = outcome == SUCCESS_RESULTS[claimed["operation"]]
            finish_pending_action(claimed["action_id"], "executed" if success else "failed", outcome)
            if success:
                return (
                    f"تم التأكيد والتنفيذ: {format_pending_action(claimed, True)}."
                    if arabic
                    else f"Confirmed and completed: {format_pending_action(claimed)}."
                )
            return (
                "وصل التأكيد، لكن تعذر إتمام الإجراء. لم يتم الإبلاغ عن نجاح أي تغيير."
                if arabic
                else "Your confirmation was received, but the appointment action could not be completed. No appointment change was reported as successful."
            )
        except Exception:
            logger.error("Pending appointment action failed", extra={"request_id": request_id})
            finish_pending_action(claimed["action_id"], "failed", "Internal action failure")
            return (
                "وصل التأكيد، لكن تعذر التحقق من تنفيذ الإجراء. تحقق من الموعد قبل المحاولة مرة أخرى."
                if arabic
                else "Your confirmation was received, but execution could not be verified. Check the appointment before trying again. No success is being claimed."
            )

    if decision == "negative":
        cancelled = cancel_pending_action(thread_id)
        if arabic:
            return (
                "تم رفض الإجراء المعلق. لم يتم تغيير أي موعد."
                if cancelled
                else "تعذر رفض الإجراء المعلق. لم يتم تأكيد أي تغيير."
            )
        return (
            "The pending appointment action was cancelled. No appointment change was made."
            if cancelled
            else "The pending appointment action could not be cancelled. No appointment change was made."
        )

    return (
        f"الإجراء المعلق: {format_pending_action(pending, True)}. لم يتم تغيير أي موعد. أرسل نعم للتأكيد أو لا للرفض."
        if arabic
        else f"A pending action is awaiting confirmation: {format_pending_action(pending)}. "
        "No appointment change has been made. Reply with the exact message YES to confirm, "
        "or NO to decline. Other messages do not approve this action."
    )


def execute_chat_turn(
    *,
    graph: Any,
    config: dict[str, Any],
    thread_id: str,
    patient_id: int,
    user_text: str,
    request_id: str,
    perform_action: Callable[[dict[str, Any], int], str],
) -> dict[str, Any]:
    """Run one patient turn with emergency bypass, confirmation gate, or graph invoke."""
    pending = get_pending_action(thread_id)
    decision = classify_confirmation(user_text)
    arabic = _is_arabic(user_text)
    sensitive = detect_escalation_trigger(user_text) == "sensitive_medical_request"

    if sensitive:
        if pending is not None:
            cancel_pending_action(thread_id, "Sensitive medical request interrupted confirmation")
        case, support_msg = _escalate([HumanMessage(content=user_text)], "sensitive_medical_request", thread_id, user_text)
        advice = (
            "لو عندك صعوبة في التنفس أو نزيف شديد، اطلب الطوارئ فورًا ولا تنتظر رد الدعم. "
            if arabic
            else "If you have trouble breathing or severe bleeding, seek emergency care now. Do not wait for support. "
        )
        answer = advice + support_msg
        response = (
            record_pending_turn(graph, config, user_text, answer)
            if graph is not None
            else {"messages": [AIMessage(content=answer)]}
        )
        response.update({
            "escalation_status": case["status"] if case else "failed",
            "escalation_case_id": case["case_id"] if case else "",
            "escalation_trigger": "sensitive_medical_request",
        })
        return response

    if graph is None:
        raise GraphUnavailableError("Service dependencies are unavailable.")

    if pending is not None:
        answer = _handle_pending_confirmation(
            thread_id=thread_id,
            pending=pending,
            decision=decision,
            arabic=arabic,
            patient_id=patient_id,
            request_id=request_id,
            perform_action=perform_action,
        )
        return record_pending_turn(graph, config, user_text, answer)

    if decision in {"affirmative", "negative"}:
        answer = (
            "لا يوجد إجراء معلق. لم يتم تغيير أي موعد."
            if arabic
            else "No pending appointment action is available. No appointment change was made."
        )
        return record_pending_turn(graph, config, user_text, answer)

    try:
        return graph.invoke(
            {
                "messages": [HumanMessage(content=user_text)],
                "id_number": patient_id,
                "thread_ref": thread_id,
                "next": "",
                "query": "",
                "current_reasoning": "",
                "escalation_case_id": "",
                "escalation_status": "",
                "escalation_trigger": "",
            },
            config=config,
        )
    except Exception:
        # A failed generation must not leave an unseen proposal confirmable.
        cancel_pending_action(thread_id, "Proposal generation failed before response")
        raise
