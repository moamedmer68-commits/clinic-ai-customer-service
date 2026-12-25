"""Dual-backend LangGraph checkpointer factory (SQLite default, PostgreSQL opt-in)."""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any, Callable

from langgraph.checkpoint.sqlite import SqliteSaver


def build_checkpointer() -> tuple[Any, Callable[[], None]]:
    """Return (checkpointer, close_fn) using CHECKPOINT_DATABASE_URL or SQLite path.

    When CHECKPOINT_DATABASE_URL starts with postgresql:// or postgres://, uses
    langgraph-checkpoint-postgres for multi-instance durable checkpoints.
    """
    database_url = os.getenv("CHECKPOINT_DATABASE_URL", "").strip()
    if database_url.startswith(("postgresql://", "postgres://")):
        try:
            from langgraph.checkpoint.postgres import PostgresSaver
        except ImportError as exc:
            raise RuntimeError(
                "PostgreSQL checkpointing requires langgraph-checkpoint-postgres to be installed."
            ) from exc
        context = PostgresSaver.from_conn_string(database_url)
        saver = context.__enter__()
        saver.setup()
        return saver, lambda: context.__exit__(None, None, None)

    db_path = Path(os.getenv("CHECKPOINT_DB_PATH", "data/conversations.sqlite3"))
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(db_path), check_same_thread=False, timeout=10)
    return SqliteSaver(connection), connection.close
