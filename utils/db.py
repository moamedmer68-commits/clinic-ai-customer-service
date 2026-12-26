"""Shared SQLAlchemy engine construction and UTC timestamp normalization helpers."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.pool import NullPool, StaticPool


def make_sql_engine(database_url: str, *, sqlite_timeout: float | None = None) -> Engine:
    """Create a SQLAlchemy engine with safe pooling defaults for SQLite and PostgreSQL."""
    kwargs: dict[str, Any] = {"pool_pre_ping": True}
    if database_url.startswith("sqlite"):
        connect_args: dict[str, Any] = {"check_same_thread": False}
        if sqlite_timeout is not None:
            connect_args["timeout"] = sqlite_timeout
        kwargs["connect_args"] = connect_args
        if database_url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool
        else:
            kwargs["poolclass"] = NullPool
    return create_engine(database_url, **kwargs)


def ensure_utc(dt: datetime) -> datetime:
    """Attach UTC tzinfo to naive datetimes returned by SQLite."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt
