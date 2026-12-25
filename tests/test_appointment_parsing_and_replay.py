from __future__ import annotations

from datetime import date

from langchain_core.messages import AIMessage, HumanMessage

from agent import (
    _appointment_context_text,
    _clarification_for_incomplete_appointment,
    _explicit_doctors,
    _explicit_slots,
)
from support.pending_actions import (
    build_prepare_tool,
    claim_pending_action,
    create_pending_action,
    finish_pending_action,
)


REF_DATE = date(2026, 12, 25)  # Friday


def test_arabic_doctor_aliases_resolve_unambiguously():
    assert _explicit_doctors("عاوز أحجز مع د. كيفن اندرسون بكرة 10:00") == ("kevin anderson",)
    assert _explicit_doctors("حجز عند الدكتورة ساره ويلسون") == ("sarah wilson",)
    assert _explicit_doctors("مع مايكل غرين يوم الاثنين القادم") == ("michael green",)
    assert _explicit_doctors("مع إيميلي جونسون أو جون دو") == ("emily johnson", "john doe")


def test_relative_english_dates_resolve_deterministically():
    assert _explicit_slots("Book today at 09:30", reference_date=REF_DATE) == ("25-12-2026 09:30",)
    assert _explicit_slots("Book tomorrow at 2:15 pm", reference_date=REF_DATE) == ("26-12-2026 14:15",)
    assert _explicit_slots("Book day after tomorrow at 11:00 am", reference_date=REF_DATE) == ("27-12-2026 11:00",)
    # REF_DATE is Friday 2026-12-25 -> next Monday is 2026-12-28
    assert _explicit_slots("Book next monday at 4 pm", reference_date=REF_DATE) == ("28-12-2026 16:00",)
    # Missing time must not produce a slot.
    assert _explicit_slots("Book tomorrow with Dr. Kevin Anderson", reference_date=REF_DATE) == ()


def test_relative_arabic_dates_resolve_deterministically():
    assert _explicit_slots("بكرة الساعة 10:30 صباحا", reference_date=REF_DATE) == ("26-12-2026 10:30",)
    assert _explicit_slots("النهاردة الساعه 5 مساء", reference_date=REF_DATE) == ("25-12-2026 17:00",)
    assert _explicit_slots("بعد بكرة 14:00", reference_date=REF_DATE) == ("27-12-2026 14:00",)
    # REF_DATE is Friday 2026-12-25 -> next Thursday (الخميس الجاي) is 2026-12-31
    assert _explicit_slots("الخميس الجاي الساعة 9 صباحا", reference_date=REF_DATE) == ("31-12-2026 09:00",)


def test_clarification_accepts_alias_and_relative_date_and_rejects_ambiguous():
    assert _clarification_for_incomplete_appointment(
        "book", "احجز مع د. كيفن أندرسون بكرة الساعة 10:30 صباحا", reference_date=REF_DATE
    ) is None
    assert _clarification_for_incomplete_appointment(
        "book", "احجز مع د. كيفن أندرسون بكرة", reference_date=REF_DATE
    ) is not None
    assert _clarification_for_incomplete_appointment(
        "book", "Book with Dr. Kevin Anderson or John Doe tomorrow at 10:00", reference_date=REF_DATE
    ) is not None


def test_multi_turn_context_combines_split_details_and_resets_after_completion():
    split_history = [
        HumanMessage(content="I want to book with Dr. Kevin Anderson"),
        AIMessage(content="Please provide the date and time.", name="supervisor"),
        HumanMessage(content="Tomorrow at 10:00"),
    ]
    ctx = _appointment_context_text(split_history, "book", reference_date=REF_DATE)
    assert _explicit_doctors(ctx) == ("kevin anderson",)
    assert _explicit_slots(ctx, reference_date=REF_DATE) == ("26-12-2026 10:00",)

    # After a completed booking confirmation, stale doctor/date must NOT leak into a new turn.
    completed_history = [
        HumanMessage(content="Book with Dr. Kevin Anderson 26-12-2026 10:00"),
        AIMessage(content="Confirmed and completed: BOOK: book an appointment with kevin anderson at 26-12-2026 10:00.", name="booking_node"),
        HumanMessage(content="Tomorrow at 11:00"),
    ]
    fresh_ctx = _appointment_context_text(completed_history, "book", reference_date=REF_DATE)
    assert _explicit_doctors(fresh_ctx) == ()
    assert _explicit_slots(fresh_ctx, reference_date=REF_DATE) == ("26-12-2026 11:00",)


def test_replay_safeguard_blocks_duplicate_executed_action_within_window(monkeypatch, tmp_path):
    monkeypatch.setenv("PENDING_ACTION_DB_PATH", str(tmp_path / "pending.sqlite3"))
    monkeypatch.setenv("PENDING_ACTION_REPLAY_WINDOW_SECONDS", "300")
    thread_ref = "thread-replay-test"
    payload = {"doctor_name": "kevin anderson", "desired_date": "26-12-2026 10:00"}

    action, created = create_pending_action(thread_ref, "book", payload)
    assert created is True
    claimed = claim_pending_action(thread_ref)
    assert claimed is not None and claimed["action_id"] == action["action_id"]
    assert finish_pending_action(claimed["action_id"], "executed", "Successfully done") is True

    # Re-preparing the exact same action within the replay window is blocked.
    replay, replay_created = create_pending_action(thread_ref, "book", payload)
    assert replay_created is False
    assert replay["action_id"] == action["action_id"]
    assert replay["status"] == "executed"

    tool = build_prepare_tool(
        thread_ref,
        expected_operation="book",
        expected_slots=("26-12-2026 10:00",),
        expected_doctors=("kevin anderson",),
    )
    msg = tool.invoke({
        "operation": "book",
        "doctor_name": "kevin anderson",
        "appointment_date": "26-12-2026 10:00",
    })
    assert "already executed recently" in msg

    # A different slot is still allowed immediately.
    different, diff_created = create_pending_action(
        thread_ref, "book", {"doctor_name": "kevin anderson", "desired_date": "26-12-2026 11:00"}
    )
    assert diff_created is True
    assert different["status"] == "pending"
