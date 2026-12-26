"""Deterministic bilingual appointment doctor/slot parsing and context aggregation."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any, Callable

from langchain_core.messages import AIMessage, HumanMessage

from data_models.constants import ALLOWED_DOCTORS, DOCTOR_ALIASES

_ARABIC_CHAR_RE = re.compile(r"[\u0600-\u06ff]")
_ARABIC_DIACRITICS_RE = re.compile(r"[\u064b-\u065f\u0640]")
_DIGIT_TRANSLATION = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

_NUMERIC_SLOT_RE = re.compile(
    r"(?<!\d)(\d{1,2}[-/]\d{1,2}[-/]\d{4})\s*(?:at\s+|الساعه\s*|ساعه\s*)?(\d{1,2}:\d{2})\s*(am|pm|صباحا|مساء|ص|م)?"
)
_TIME_PART_SRC = r"(?:\s*(?:at|الساعه|ساعه))?\s*(\d{1,2}(?::\d{2})?)\s*(am|pm|صباحا|مساء|ص|م)?"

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


def _is_arabic(query: str) -> bool:
    return bool(_ARABIC_CHAR_RE.search(query))


def _normalize_text(value: str) -> str:
    text = value.casefold().translate(_DIGIT_TRANSLATION)
    text = _ARABIC_DIACRITICS_RE.sub("", text)
    text = text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    return " ".join(text.split())


_FULL_DOCTOR_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (name, re.compile(r"\b" + re.escape(name) + r"\b")) for name in sorted(ALLOWED_DOCTORS)
)
_LAST_NAME_DOCTOR_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (name, re.compile(r"\b" + re.escape(name.split()[-1]) + r"\b")) for name in sorted(ALLOWED_DOCTORS)
)
_NORMALIZED_DOCTOR_ALIASES: tuple[tuple[str, tuple[str, ...]], ...] = tuple(
    (canonical, tuple(_normalize_text(alias) for alias in aliases))
    for canonical, aliases in DOCTOR_ALIASES.items()
)


def _next_weekday(base: date, target_weekday: int) -> date:
    days_ahead = (target_weekday - base.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    return base + timedelta(days=days_ahead)


def _build_relative_date_patterns() -> tuple[tuple[re.Pattern[str], Callable[[date], date]], ...]:
    specs: list[tuple[str, Callable[[date], date]]] = [
        (r"day\s+after\s+tomorrow", lambda ref: ref + timedelta(days=2)),
        (r"tomorrow", lambda ref: ref + timedelta(days=1)),
        (r"today", lambda ref: ref),
        (r"بعد\s+بكره|بعد\s+غد", lambda ref: ref + timedelta(days=2)),
        (r"بكره|غدا", lambda ref: ref + timedelta(days=1)),
        (r"اليوم|النهارده", lambda ref: ref),
    ]
    for name, wd in _ENGLISH_WEEKDAYS.items():
        specs.append((rf"next\s+{name}", lambda ref, w=wd: _next_weekday(ref, w)))
    for name, wd in _ARABIC_WEEKDAYS.items():
        specs.append((rf"(?:يوم\s+)?{name}\s+(?:القادم|الجاي)", lambda ref, w=wd: _next_weekday(ref, w)))
    return tuple(
        (re.compile(rf"(?<!\w)(?:{date_pat}){_TIME_PART_SRC}(?!\w)"), resolver)
        for date_pat, resolver in specs
    )


_RELATIVE_DATE_PATTERNS = _build_relative_date_patterns()


def _explicit_doctors(query: str) -> tuple[str, ...]:
    text = query.casefold()
    norm = _normalize_text(query)
    full = {name for name, pattern in _FULL_DOCTOR_PATTERNS if pattern.search(text)}
    for canonical, aliases in _NORMALIZED_DOCTOR_ALIASES:
        if any(alias in norm for alias in aliases):
            full.add(canonical)
    if full:
        return tuple(sorted(full))
    return tuple(name for name, pattern in _LAST_NAME_DOCTOR_PATTERNS if pattern.search(text))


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


def _explicit_slots(query: str, *, reference_date: date | None = None) -> tuple[str, ...]:
    ref = reference_date or datetime.now().date()
    normalized = _normalize_text(query)
    matches: list[tuple[int, str]] = []
    occupied_spans: list[tuple[int, int]] = []

    def _overlaps(start: int, end: int) -> bool:
        return any(not (end <= s or start >= e) for s, e in occupied_spans)

    for m in _NUMERIC_SLOT_RE.finditer(normalized):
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

    for rel_pattern, resolver in _RELATIVE_DATE_PATTERNS:
        target_day = resolver(ref)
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


def _extract_human_text(message: Any) -> str | None:
    if isinstance(message, HumanMessage):
        content = message.content
    elif isinstance(message, dict) and message.get("role") in {"user", "human"}:
        content = message.get("content", "")
    elif getattr(message, "type", None) in {"human", "user"}:
        content = getattr(message, "content", "")
    else:
        return None
    if isinstance(content, str) and content.strip():
        return content.strip()
    return None


def _latest_human_query(messages: list[Any]) -> str:
    """Return the newest patient message from a persisted LangGraph history."""
    for message in reversed(messages):
        text = _extract_human_text(message)
        if text is not None:
            return text
    return ""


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
        text = _extract_human_text(message)
        if text is not None:
            trailing.append(text)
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
