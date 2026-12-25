"""Deterministic, session-scoped appointment mutation confirmation.

The LLM may prepare an exact action, but it never executes an appointment mutation
directly. A pending action is claimed and executed by the API only after an exact
affirmative message arrives in the same patient/session thread.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from langchain_core.tools import tool
from sqlalchemy import (
    CheckConstraint,
    Column,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    delete,
    select,
    update,
)
from sqlalchemy.pool import NullPool, StaticPool

ALLOWED_DOCTORS = {
    "kevin anderson", "robert martinez", "susan davis", "daniel miller",
    "sarah wilson", "michael green", "lisa brown", "jane smith",
    "emily johnson", "john doe",
}
DOCTOR_ALIASES: dict[str, tuple[str, ...]] = {
    "kevin anderson": ("كيفن أندرسون", "كيفن اندرسون", "كيفين اندرسون", "كيفين أندرسون"),
    "robert martinez": ("روبرت مارتينيز", "روبرت مارتنيز"),
    "susan davis": ("سوزان ديفيس", "سوزان ديفس"),
    "daniel miller": ("دانيال ميلر", "دانييل ميلر"),
    "sarah wilson": ("سارة ويلسون", "ساره ويلسون"),
    "michael green": ("مايكل جرين", "مايكل غرين"),
    "lisa brown": ("ليزا براون", "ليسا براون"),
    "jane smith": ("جين سميث",),
    "emily johnson": ("إيميلي جونسون", "ايميلي جونسون", "إميلي جونسون", "اميلي جونسون"),
    "john doe": ("جون دو",),
}
DEFAULT_TTL_SECONDS = 900
DEFAULT_REPLAY_WINDOW_SECONDS = 300
VALID_OPERATIONS = {"book", "cancel", "reschedule"}
TERMINAL_STATUSES = {"executed", "cancelled", "failed", "expired"}


metadata = MetaData()
pending_actions_table = Table(
    "pending_appointment_actions",
    metadata,
    Column("action_id", String(64), primary_key=True),
    Column("thread_ref", String(256), nullable=False),
    Column("operation", String(24), nullable=False),
    Column("payload_json", Text, nullable=False),
    Column("status", String(24), nullable=False),
    Column("created_at", Integer, nullable=False),
    Column("expires_at", Integer, nullable=False),
    Column("outcome", Text, nullable=True),
    CheckConstraint("operation IN ('book', 'cancel', 'reschedule')", name="ck_pending_op"),
    CheckConstraint(
        "status IN ('pending', 'processing', 'executed', 'cancelled', 'failed', 'expired')",
        name="ck_pending_status",
    ),
)
Index("idx_pending_actions_thread_status", pending_actions_table.c.thread_ref, pending_actions_table.c.status, pending_actions_table.c.expires_at)

_ENGINES: dict[str, Any] = {}


def _database_path() -> Path:
    path = Path(os.getenv("PENDING_ACTION_DB_PATH", "data/pending_actions.sqlite3")).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _connect() -> sqlite3.Connection:
    """Open a raw SQLite connection to the configured local pending-actions store."""
    connection = sqlite3.connect(str(_database_path()), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 10000")
    metadata.create_all(_engine())
    return connection


def _database_url() -> str:
    configured = os.getenv("PENDING_ACTION_DATABASE_URL", "").strip()
    if configured:
        return configured
    return f"sqlite:///{_database_path().resolve().as_posix()}"


def _engine():
    url = _database_url()
    cached = _ENGINES.get(url)
    if cached is not None:
        return cached
    kwargs: dict[str, Any] = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 10}
        if url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool
        else:
            kwargs["poolclass"] = NullPool
    engine = create_engine(url, **kwargs)
    metadata.create_all(engine)
    if not url.startswith("sqlite:///"):
        _ENGINES[url] = engine
    return engine


def _now() -> int:
    return int(datetime.now(timezone.utc).timestamp())


def _validate_datetime(value: Any, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a date and time in DD-MM-YYYY HH:MM format")
    try:
        return datetime.strptime(value.strip(), "%d-%m-%Y %H:%M").strftime("%d-%m-%Y %H:%M")
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a real date and time in DD-MM-YYYY HH:MM format") from exc


def validate_action(operation: str, payload: dict[str, Any]) -> dict[str, str]:
    """Normalize a pending action and reject unknown or incomplete mutation details."""
    if operation not in VALID_OPERATIONS:
        raise ValueError("Unsupported appointment action")
    doctor_name = payload.get("doctor_name")
    if not isinstance(doctor_name, str) or doctor_name.strip().casefold() not in ALLOWED_DOCTORS:
        raise ValueError("Select a supported doctor name")
    normalized: dict[str, str] = {"doctor_name": doctor_name.strip().casefold()}
    if operation in {"book", "cancel"}:
        field_name = "desired_date" if operation == "book" else "date"
        normalized[field_name] = _validate_datetime(payload.get(field_name), field_name)
    else:
        normalized["old_date"] = _validate_datetime(payload.get("old_date"), "old_date")
        normalized["new_date"] = _validate_datetime(payload.get("new_date"), "new_date")
        if normalized["old_date"] == normalized["new_date"]:
            raise ValueError("The new appointment time must differ from the current time")
    return normalized


def _replay_window_seconds() -> int:
    try:
        return max(0, min(int(os.getenv("PENDING_ACTION_REPLAY_WINDOW_SECONDS", str(DEFAULT_REPLAY_WINDOW_SECONDS))), 3600))
    except ValueError:
        return DEFAULT_REPLAY_WINDOW_SECONDS


def create_pending_action(
    thread_ref: str,
    operation: str,
    payload: dict[str, Any],
    *,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
) -> tuple[dict[str, Any], bool]:
    """Create one pending action per conversation, without performing the mutation."""
    if not isinstance(thread_ref, str) or not thread_ref.strip():
        raise ValueError("A session-scoped thread reference is required")
    normalized = validate_action(operation, payload)
    now = _now()
    ttl = max(60, min(int(ttl_seconds), 3600))
    replay_window = _replay_window_seconds()
    encoded = json.dumps(normalized, sort_keys=True, separators=(",", ":"))

    engine = _engine()
    with engine.begin() as conn:
        conn.execute(
            update(pending_actions_table)
            .where(pending_actions_table.c.status == "pending", pending_actions_table.c.expires_at <= now)
            .values(status="expired", outcome="Confirmation expired")
        )
        existing = conn.execute(
            select(pending_actions_table)
            .where(
                pending_actions_table.c.thread_ref == thread_ref,
                pending_actions_table.c.status.in_(("pending", "processing")),
            )
            .order_by(pending_actions_table.c.created_at.desc())
            .limit(1)
        ).mappings().first()
        if existing is not None:
            return dict(existing), False

        if replay_window > 0:
            replayed = conn.execute(
                select(pending_actions_table)
                .where(
                    pending_actions_table.c.thread_ref == thread_ref,
                    pending_actions_table.c.operation == operation,
                    pending_actions_table.c.payload_json == encoded,
                    pending_actions_table.c.status == "executed",
                    pending_actions_table.c.created_at > now - replay_window,
                )
                .order_by(pending_actions_table.c.created_at.desc())
                .limit(1)
            ).mappings().first()
            if replayed is not None:
                return dict(replayed), False

        action_id = "PA-" + uuid4().hex[:16].upper()
        conn.execute(
            pending_actions_table.insert().values(
                action_id=action_id,
                thread_ref=thread_ref,
                operation=operation,
                payload_json=encoded,
                status="pending",
                created_at=now,
                expires_at=now + ttl,
            )
        )
        row = conn.execute(
            select(pending_actions_table).where(pending_actions_table.c.action_id == action_id)
        ).mappings().first()
        return dict(row), True


def _deserialize(row: Any) -> dict[str, Any]:
    result = dict(row)
    result["payload"] = json.loads(result.pop("payload_json"))
    return result


def get_pending_action(thread_ref: str) -> dict[str, Any] | None:
    """Return an unexpired pending action for this exact patient/session thread."""
    now = _now()
    engine = _engine()
    with engine.begin() as conn:
        conn.execute(
            update(pending_actions_table)
            .where(
                pending_actions_table.c.thread_ref == thread_ref,
                pending_actions_table.c.status == "pending",
                pending_actions_table.c.expires_at <= now,
            )
            .values(status="expired", outcome="Confirmation expired")
        )
        row = conn.execute(
            select(pending_actions_table)
            .where(
                pending_actions_table.c.thread_ref == thread_ref,
                pending_actions_table.c.status == "pending",
                pending_actions_table.c.expires_at > now,
            )
            .order_by(pending_actions_table.c.created_at.desc())
            .limit(1)
        ).mappings().first()
    return _deserialize(row) if row else None


def claim_pending_action(thread_ref: str) -> dict[str, Any] | None:
    """Atomically claim the pending action so repeated requests cannot execute it twice."""
    now = _now()
    engine = _engine()
    with engine.begin() as conn:
        conn.execute(
            update(pending_actions_table)
            .where(
                pending_actions_table.c.thread_ref == thread_ref,
                pending_actions_table.c.status == "pending",
                pending_actions_table.c.expires_at <= now,
            )
            .values(status="expired", outcome="Confirmation expired")
        )
        row = conn.execute(
            select(pending_actions_table)
            .where(
                pending_actions_table.c.thread_ref == thread_ref,
                pending_actions_table.c.status == "pending",
                pending_actions_table.c.expires_at > now,
            )
            .order_by(pending_actions_table.c.created_at.desc())
            .limit(1)
        ).mappings().first()
        if row is None:
            return None
        result = conn.execute(
            update(pending_actions_table)
            .where(
                pending_actions_table.c.action_id == row["action_id"],
                pending_actions_table.c.status == "pending",
                pending_actions_table.c.expires_at > now,
            )
            .values(status="processing")
        )
        if result.rowcount != 1:
            return None
        return _deserialize(row)


def finish_pending_action(action_id: str, status: str, outcome: str) -> bool:
    if status not in TERMINAL_STATUSES:
        raise ValueError("Invalid terminal pending-action status")
    engine = _engine()
    with engine.begin() as conn:
        result = conn.execute(
            update(pending_actions_table)
            .where(
                pending_actions_table.c.action_id == action_id,
                pending_actions_table.c.status == "processing",
            )
            .values(status=status, outcome=str(outcome)[:500])
        )
        return result.rowcount == 1


def cancel_pending_action(thread_ref: str, outcome: str = "Patient declined confirmation") -> bool:
    engine = _engine()
    with engine.begin() as conn:
        result = conn.execute(
            update(pending_actions_table)
            .where(
                pending_actions_table.c.thread_ref == thread_ref,
                pending_actions_table.c.status == "pending",
            )
            .values(status="cancelled", outcome=outcome[:500])
        )
        return result.rowcount == 1


def purge_terminal_pending_actions(older_than_epoch: int) -> int:
    """Delete terminal pending actions created before the given UTC epoch timestamp."""
    engine = _engine()
    with engine.begin() as conn:
        result = conn.execute(
            delete(pending_actions_table).where(
                pending_actions_table.c.status.in_(tuple(TERMINAL_STATUSES)),
                pending_actions_table.c.created_at < int(older_than_epoch),
            )
        )
        return int(result.rowcount or 0)


def format_pending_action(action: dict[str, Any], arabic: bool = False) -> str:
    payload = _deserialize(action) if "payload_json" in action else action
    details = payload["payload"]
    operation = payload["operation"]
    doctor = details["doctor_name"]
    if arabic:
        if operation == "book":
            return f"حجز موعد مع {doctor} في {details['desired_date']}"
        if operation == "cancel":
            return f"إلغاء الموعد مع {doctor} في {details['date']}"
        return f"تعديل الموعد مع {doctor} من {details['old_date']} إلى {details['new_date']}"
    if operation == "book":
        summary = f"book an appointment with {doctor} at {details['desired_date']}"
    elif operation == "cancel":
        summary = f"cancel the appointment with {doctor} at {details['date']}"
    else:
        summary = (
            f"reschedule the appointment with {doctor} from {details['old_date']} "
            f"to {details['new_date']}"
        )
    return f"{operation.upper()}: {summary}"


def build_prepare_tool(thread_ref: str, expected_operation: str | None = None, expected_slots: tuple[str, ...] | None = None, expected_doctors: tuple[str, ...] | None = None):
    """Build the only appointment-mutation-related tool the LLM is allowed to call."""
    @tool
    def prepare_appointment_change(
        operation: Literal["book", "cancel", "reschedule"],
        doctor_name: Literal[
            "kevin anderson", "robert martinez", "susan davis", "daniel miller",
            "sarah wilson", "michael green", "lisa brown", "jane smith",
            "emily johnson", "john doe",
        ],
        appointment_date: str | None = None,
        old_appointment_date: str | None = None,
        new_appointment_date: str | None = None,
    ) -> str:
        """Prepare a booking, cancellation, or reschedule for patient confirmation. This never mutates the appointment schedule."""
        try:
            if expected_operation is not None and operation != expected_operation:
                raise ValueError("Operation does not match the routed patient request")
            if operation == "book":
                payload = {"doctor_name": doctor_name, "desired_date": appointment_date}
            elif operation == "cancel":
                payload = {"doctor_name": doctor_name, "date": appointment_date}
            else:
                payload = {
                    "doctor_name": doctor_name,
                    "old_date": old_appointment_date,
                    "new_date": new_appointment_date,
                }
            if expected_doctors is not None and (len(expected_doctors) != 1 or doctor_name not in expected_doctors):
                raise ValueError("Doctor must match the explicit patient request")
            if expected_slots is not None:
                validated = validate_action(operation, payload)
                proposed_slots = ((validated["desired_date"],) if operation == "book" else
                                  (validated["date"],) if operation == "cancel" else
                                  (validated["old_date"], validated["new_date"]))
                if proposed_slots != expected_slots:
                    raise ValueError("Appointment times must match the explicit patient request")
            action, created = create_pending_action(thread_ref, operation, payload)
        except (ValueError, TypeError) as exc:
            return f"No action was prepared. Ask for the missing or correctly formatted details: {exc}."

        label = format_pending_action(action)
        if not created:
            if action.get("status") == "executed":
                return (
                    f"This identical appointment action was already executed recently ({action['action_id']}): {label}. "
                    "It will not be prepared again to prevent duplicate changes."
                )
            return (
                f"An appointment action is already awaiting confirmation for this conversation: {label}. "
                "Do not replace it or claim any change was made."
            )
        return (
            f"Prepared pending action {action['action_id']}: {label}. NO APPOINTMENT CHANGE HAS BEEN MADE. "
            "Tell the patient the exact action above and ask for a separate, explicit confirmation. "
            "The API executes only this stored action if the next message is exactly YES (or نعم/أيوه). "
            "The exact message NO (or لا) declines it. Any other message does not cause a mutation."
        )

    return prepare_appointment_change


def classify_confirmation(message: str) -> str:
    """Classify only exact short phrases; mixed/ambiguous sentences never approve a mutation."""
    normalized = unicodedata.normalize("NFKC", message or "").casefold().strip()
    normalized = normalized.replace("ـ", "")
    normalized = re.sub(r"[.!?؟،,;:]+", " ", normalized)
    normalized = " ".join(normalized.split())
    # Keep this deliberately narrow: the user must send a standalone confirmation.
    affirmative = {"yes", "نعم", "ايوه", "أيوه", "أيوة"}
    negative = {"no", "لا"}
    if normalized in affirmative:
        return "affirmative"
    if normalized in negative:
        return "negative"
    return "ambiguous"
