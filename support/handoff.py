from __future__ import annotations

import hashlib
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from sqlalchemy import Column, MetaData, String, Table, Text, delete, select, update
from sqlalchemy.exc import SQLAlchemyError

from utils.db import make_sql_engine


HandoffStatus = Literal["pending", "acknowledged", "resolved", "cancelled"]
_VALID_HANDOFF_STATUSES = {"pending", "acknowledged", "resolved", "cancelled"}
_ALLOWED_HANDOFF_TRANSITIONS = {
    "pending": {"acknowledged", "cancelled"},
    "acknowledged": {"resolved", "cancelled"},
    "resolved": set(),
    "cancelled": set(),
}

_CASE_ID_RE = re.compile(r"[^A-Z0-9_-]+")
_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w.-]+\.\w+\b")
_LONG_NUMBER_RE = re.compile(r"\b\d{7,16}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+\d{1,3}[\s.-]?)?(?:\d{3,4}[\s.-]?){2,3}\d{3,4}(?!\d)")

metadata = MetaData()
handoff_cases = Table(
    "handoff_cases",
    metadata,
    Column("case_id", String(64), primary_key=True),
    Column("created_at", String(40), nullable=False),
    Column("updated_at", String(40), nullable=False),
    Column("status", String(24), nullable=False, index=True),
    Column("trigger", String(64), nullable=False),
    Column("summary", Text, nullable=False),
    Column("thread_ref", String(256), nullable=True),
)

_ENGINES: dict[str, Any] = {}
_INITIALIZED_URLS: set[str] = set()


class HandoffError(RuntimeError):
    """Raised when a human-handoff case cannot be created or updated."""


def default_handoff_db_path() -> Path:
    return Path(__file__).resolve().parents[1] / "data" / "human_handoffs.sqlite3"


def _db_path(path: str | Path | None = None) -> Path:
    if path is not None:
        return Path(path)
    configured = os.getenv("HANDOFF_DB_PATH")
    return Path(configured) if configured else default_handoff_db_path()


def _database_url(db_path: str | Path | None = None) -> str:
    if db_path is not None:
        return f"sqlite:///{Path(db_path).resolve().as_posix()}"
    configured_url = os.getenv("HANDOFF_DATABASE_URL", "").strip()
    if configured_url:
        return configured_url
    return f"sqlite:///{_db_path().resolve().as_posix()}"


def _engine(db_path: str | Path | None = None):
    url = _database_url(db_path)
    if url.startswith("sqlite:///"):
        Path(url.replace("sqlite:///", "", 1)).parent.mkdir(parents=True, exist_ok=True)
    cached = _ENGINES.get(url)
    if cached is not None:
        return cached
    engine = make_sql_engine(url, sqlite_timeout=10)
    if not url.startswith("sqlite:///") or url in ("sqlite://", "sqlite:///:memory:"):
        _ENGINES[url] = engine
    return engine


def _ensure_schema(engine) -> None:
    url = str(engine.url)
    if url.startswith("sqlite:///"):
        sqlite_file = Path(url.replace("sqlite:///", "", 1))
        if url in _INITIALIZED_URLS and sqlite_file.exists() and sqlite_file.stat().st_size > 0:
            return
    elif url in _INITIALIZED_URLS:
        return
    metadata.create_all(engine)
    _INITIALIZED_URLS.add(url)


def _sqlite_file_exists(db_path: str | Path | None = None) -> bool:
    if db_path is None and os.getenv("HANDOFF_DATABASE_URL", "").strip():
        return True
    return _db_path(db_path).exists()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _redact_sensitive(text: str) -> str:
    text = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    text = _LONG_NUMBER_RE.sub("[REDACTED_ID]", text)
    return _PHONE_RE.sub("[REDACTED_PHONE]", text)


def _message_role(message: Any) -> str:
    if isinstance(message, dict):
        role = message.get("role") or message.get("type") or "message"
        return str(role)
    message_type = getattr(message, "type", None)
    if message_type:
        return str(message_type)
    return "message"


def _message_content(message: Any) -> str:
    content = message.get("content", "") if isinstance(message, dict) else getattr(message, "content", "")
    if not isinstance(content, str):
        return str(content)
    return content


def build_handoff_summary(messages: list[Any], max_messages: int = 6, max_chars_per_message: int = 600) -> str:
    """Build a bounded, privacy-minimized summary from the latest conversation turns."""
    lines: list[str] = []
    for message in messages[-max_messages:]:
        role = _message_role(message).lower()
        if role in {"human", "user"}:
            label = "Patient"
        elif role == "ai":
            label = "Assistant"
        else:
            label = role.title()
        content = _redact_sensitive(_message_content(message).strip())
        if not content:
            continue
        if len(content) > max_chars_per_message:
            content = content[: max_chars_per_message - 3].rstrip() + "..."
        lines.append(f"{label}: {content}")
    return "\n".join(lines) or "No conversation context was available."


def _new_case_id() -> str:
    suffix = hashlib.sha256(uuid4().bytes).hexdigest()[:10].upper()
    return _CASE_ID_RE.sub("", f"HND-{datetime.now(timezone.utc):%Y%m%d}-{suffix}")


def create_handoff_case(
    messages: list[Any],
    trigger: str,
    *,
    thread_ref: str | None = None,
    db_path: str | Path | None = None,
) -> dict[str, str]:
    """Create a pending handoff case without claiming human response."""
    case_id = _new_case_id()
    now = _utc_now()
    summary = build_handoff_summary(messages)
    safe_thread_ref = _redact_sensitive(thread_ref) if thread_ref else None
    try:
        engine = _engine(db_path)
        _ensure_schema(engine)
        with engine.begin() as conn:
            conn.execute(
                handoff_cases.insert().values(
                    case_id=case_id,
                    created_at=now,
                    updated_at=now,
                    status="pending",
                    trigger=trigger,
                    summary=summary,
                    thread_ref=safe_thread_ref,
                )
            )
    except SQLAlchemyError as exc:
        raise HandoffError("Unable to persist the handoff case") from exc
    case = {
        "case_id": case_id,
        "status": "pending",
        "trigger": trigger,
        "created_at": now,
        "summary": summary,
    }
    try:
        from support.handoff_notifier import notify_handoff_created
        notify_handoff_created(case)
    except Exception:
        # Notification failures must never lose or block the persisted handoff case.
        pass
    return case


def get_handoff_case(case_id: str, *, db_path: str | Path | None = None) -> dict[str, str] | None:
    if not _sqlite_file_exists(db_path):
        return None
    engine = _engine(db_path)
    _ensure_schema(engine)
    with engine.connect() as conn:
        row = conn.execute(
            select(
                handoff_cases.c.case_id,
                handoff_cases.c.created_at,
                handoff_cases.c.updated_at,
                handoff_cases.c.status,
                handoff_cases.c.trigger,
                handoff_cases.c.summary,
                handoff_cases.c.thread_ref,
            ).where(handoff_cases.c.case_id == case_id)
        ).mappings().first()
    return dict(row) if row else None


def update_handoff_status(
    case_id: str,
    status: HandoffStatus,
    *,
    db_path: str | Path | None = None,
) -> bool:
    if status not in _VALID_HANDOFF_STATUSES:
        raise ValueError(f"Unsupported handoff status: {status}")
    if not _sqlite_file_exists(db_path):
        return False
    now = _utc_now()
    engine = _engine(db_path)
    _ensure_schema(engine)
    with engine.begin() as conn:
        current_row = conn.execute(
            select(handoff_cases.c.status).where(handoff_cases.c.case_id == case_id)
        ).first()
        if current_row is None:
            return False
        current = str(current_row[0])
        if status == current:
            return True
        if status not in _ALLOWED_HANDOFF_TRANSITIONS.get(current, set()):
            raise ValueError(f"Invalid handoff status transition: {current} -> {status}")
        result = conn.execute(
            update(handoff_cases)
            .where(handoff_cases.c.case_id == case_id, handoff_cases.c.status == current)
            .values(status=status, updated_at=now)
        )
        return result.rowcount == 1


def list_pending_handoffs(*, db_path: str | Path | None = None, limit: int = 50) -> list[dict[str, str]]:
    if not _sqlite_file_exists(db_path):
        return []
    safe_limit = max(1, min(int(limit), 200))
    engine = _engine(db_path)
    _ensure_schema(engine)
    with engine.connect() as conn:
        rows = conn.execute(
            select(
                handoff_cases.c.case_id,
                handoff_cases.c.created_at,
                handoff_cases.c.updated_at,
                handoff_cases.c.status,
                handoff_cases.c.trigger,
                handoff_cases.c.summary,
                handoff_cases.c.thread_ref,
            )
            .where(handoff_cases.c.status.in_(("pending", "acknowledged")))
            .order_by(handoff_cases.c.created_at.asc())
            .limit(safe_limit)
        ).mappings().all()
    return [dict(row) for row in rows]


def purge_closed_handoffs(older_than_iso: str, *, db_path: str | Path | None = None) -> int:
    """Delete resolved or cancelled handoff cases updated before the given UTC ISO timestamp."""
    if not _sqlite_file_exists(db_path):
        return 0
    engine = _engine(db_path)
    _ensure_schema(engine)
    with engine.begin() as conn:
        result = conn.execute(
            delete(handoff_cases).where(
                handoff_cases.c.status.in_(("resolved", "cancelled")),
                handoff_cases.c.updated_at < older_than_iso,
            )
        )
        return int(result.rowcount or 0)


def format_handoff_response(case: dict[str, str], arabic: bool = False) -> str:
    if arabic:
        return (
            f"تم تسجيل طلبك في قائمة الدعم المحلية. رقم الحالة: {case['case_id']}. "
            "الحالة بانتظار مراجعة بشرية؛ لم يصل رد من موظف حتى الآن."
        )
    return (
        "I’ve escalated this request to the clinic support queue. "
        f"Your case ID is {case['case_id']}. "
        "The current status is pending human review. "
        "I have not received a human response yet."
    )


def format_handoff_failure(arabic: bool = False) -> str:
    if arabic:
        return "تعذر تسجيل طلب الدعم. لم يتم التواصل مع موظف؛ تواصل مع العيادة مباشرة."
    return (
        "I’m unable to create the human-support case right now. "
        "No human has been contacted through the system. Please contact the clinic directly."
    )


def detect_escalation_trigger(query: str) -> str | None:
    """Detect high-confidence user-requested or sensitive escalation signals."""
    normalized = re.sub(r"\s+", " ", query.casefold()).strip()
    arabic = re.sub(r"[\u064b-\u065f\u0640]", "", normalized)
    if re.search(r"صعوب[هة] (?:في )?التنفس|مش قادر اتنفس|اختناق|نزيف (?:شديد|غزير|مستمر)|(?:severe|heavy|uncontrolled) bleeding|difficulty breathing|can.t breathe|trouble breathing", arabic):
        return "sensitive_medical_request"
    if re.search(r"شكوى|شكوه|اشتكي|أشتكي", arabic):
        return "complaint_requested"
    if re.search(r"(?:اكلم|أكلم|اتكلم|أتكلم|حولني|تواصل|كلم).{0,35}(?:موظف|بشري|شخص|الاستقبال|خدمة العملاء)", arabic):
        return "human_requested"
    if re.search(r"(?:الم|ألم|وجع|تورم).{0,15}(?:شديد|قوي)|(?:شديد|قوي).{0,15}(?:الم|ألم|وجع|تورم)", arabic):
        return "sensitive_medical_request"
    if re.search(r"\b(speak|talk|connect|transfer)\b.{0,40}\b(human|person|representative|operator|manager)\b", normalized):
        return "human_requested"
    if re.search(r"\b(human|person|representative|operator|manager)\b.{0,40}\b(agent|support|help|please)\b", normalized):
        return "human_requested"
    if re.search(r"\b(file|make|submit|register|raise)\b.{0,30}\b(a )?(complaint|complain)\b", normalized) or "formal complaint" in normalized:
        return "complaint_requested"
    if re.search(r"\b(speak|talk|connect)\b.{0,40}\b(manager|supervisor)\b", normalized):
        return "complaint_requested"
    if re.search(r"\b(urgent|severe|heavy)\b.{0,30}\b(bleeding|pain|swelling|swollen|infection)\b", normalized):
        return "sensitive_medical_request"
    return None


__all__ = [
    "HandoffError",
    "build_handoff_summary",
    "create_handoff_case",
    "default_handoff_db_path",
    "detect_escalation_trigger",
    "format_handoff_failure",
    "format_handoff_response",
    "get_handoff_case",
    "handoff_cases",
    "list_pending_handoffs",
    "purge_closed_handoffs",
    "update_handoff_status",
]
