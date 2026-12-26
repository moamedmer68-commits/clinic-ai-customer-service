from __future__ import annotations

import hashlib
import os
from datetime import datetime, timedelta, timezone

from sqlalchemy import DateTime, Integer, String, delete
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from utils.db import ensure_utc, make_sql_engine


class SecurityBase(DeclarativeBase):
    pass


class LoginThrottle(SecurityBase):
    __tablename__ = "login_throttles"

    identifier_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    failures: Mapped[int] = mapped_column(Integer, default=0)
    window_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SecurityAuditEvent(SecurityBase):
    __tablename__ = "security_audit_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    request_id: Mapped[str] = mapped_column(String(64), index=True)
    target_account_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


def make_security_engine(database_url: str):
    return make_sql_engine(database_url)


def initialize_security_tables(engine) -> None:
    SecurityBase.metadata.create_all(engine)


def security_session_factory(engine):
    return sessionmaker(bind=engine, expire_on_commit=False, class_=Session)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _identifier(email: str) -> str:
    # Store only a one-way identifier; never persist the submitted email in throttle records.
    normalized = email.strip().lower().encode("utf-8")
    return hashlib.sha256(normalized).hexdigest()


def login_is_locked(db: Session, email: str) -> bool:
    row = db.get(LoginThrottle, _identifier(email))
    if row is None or row.locked_until is None:
        return False
    if ensure_utc(row.locked_until) <= _now():
        row.locked_until = None
        row.failures = 0
        row.window_started_at = _now()
        db.commit()
        return False
    return True


def record_login_failure(
    db: Session,
    email: str,
    *,
    max_attempts: int = 5,
    window_minutes: int = 15,
    lock_minutes: int = 15,
) -> None:
    now = _now()
    key = _identifier(email)
    row = db.get(LoginThrottle, key)
    if row is None:
        row = LoginThrottle(identifier_hash=key, failures=0, window_started_at=now)
        db.add(row)
        db.flush()
    if now - ensure_utc(row.window_started_at) > timedelta(minutes=window_minutes):
        row.failures = 0
        row.window_started_at = now
        row.locked_until = None
    row.failures += 1
    if row.failures >= max_attempts:
        row.locked_until = now + timedelta(minutes=lock_minutes)
    db.commit()


def clear_login_failures(db: Session, email: str) -> None:
    db.execute(delete(LoginThrottle).where(LoginThrottle.identifier_hash == _identifier(email)))
    db.commit()


def check_and_record_rate_limit(
    db: Session,
    identifier: str,
    *,
    max_attempts: int,
    window_minutes: int = 15,
    lock_minutes: int = 15,
) -> bool:
    """Return True if the identifier is allowed; False if temporarily rate-limited."""
    if login_is_locked(db, identifier):
        return False
    record_login_failure(
        db,
        identifier,
        max_attempts=max_attempts,
        window_minutes=window_minutes,
        lock_minutes=lock_minutes,
    )
    return True


def write_audit_event(
    db: Session, *, event_type: str, request_id: str, target_account_id: int | None = None
) -> None:
    # Deliberately excludes email, phone, patient ID, passwords, tokens and request bodies.
    db.add(SecurityAuditEvent(
        event_type=event_type[:64],
        request_id=request_id[:64],
        target_account_id=target_account_id,
        created_at=_now(),
    ))
    db.commit()
