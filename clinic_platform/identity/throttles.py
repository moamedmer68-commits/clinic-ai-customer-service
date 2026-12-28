"""Shared PostgreSQL abuse throttling via login_throttles (Feature 003)."""

from __future__ import annotations

from datetime import datetime, timezone
import math

from sqlalchemy import text
from sqlalchemy.engine import Engine


class ThrottleLockedError(Exception):
    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__("throttled")
        self.retry_after_seconds = max(1, retry_after_seconds)


def _utcnow(now: datetime | None) -> datetime:
    return now if now is not None else datetime.now(timezone.utc)


def check_throttle(engine: Engine, bucket_digest: str, *, now: datetime | None = None) -> None:
    instant = _utcnow(now)
    with engine.begin() as db:
        row = db.execute(
            text("SELECT blocked_until, attempts FROM identity_throttle_state(:bucket, :now)"),
            {"bucket": bucket_digest, "now": instant},
        ).one_or_none()
    if row is not None and row.blocked_until is not None and row.blocked_until > instant:
        remaining = math.ceil((row.blocked_until - instant).total_seconds())
        raise ThrottleLockedError(max(1, remaining))


def record_failure(
    engine: Engine,
    bucket_digest: str,
    *,
    max_attempts: int = 5,
    window_minutes: int = 15,
    lock_minutes: int = 15,
    now: datetime | None = None,
) -> tuple[int, datetime | None]:
    instant = _utcnow(now)
    with engine.begin() as db:
        row = db.execute(
            text(
                "SELECT attempts, blocked_until FROM "
                "identity_throttle_record_failure(:bucket, :max_attempts, :window_minutes, :lock_minutes, :now)"
            ),
            {
                "bucket": bucket_digest,
                "max_attempts": max_attempts,
                "window_minutes": window_minutes,
                "lock_minutes": lock_minutes,
                "now": instant,
            },
        ).one()
    return int(row.attempts), row.blocked_until


def clear_throttle(engine: Engine, bucket_digest: str) -> None:
    with engine.begin() as db:
        db.execute(text("SELECT identity_throttle_clear(:bucket)"), {"bucket": bucket_digest})
