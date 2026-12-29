"""Shared-store persistence and concurrency tests across SQLite and PostgreSQL 16 (G07-02)."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import os
import threading
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from deployment.init_postgres_stores import init_all_stores
from support import handoff as handoff_module
from support import pending_actions as pending_module


@pytest.fixture(params=["sqlite", "postgresql"] if os.getenv("CAREDESK_TEST_POSTGRES_URL") else ["sqlite"])
def shared_store_url(request, tmp_path, monkeypatch):
    admin = None
    schema = None
    url = ""
    try:
        if request.param == "postgresql":
            base = make_url(os.environ["CAREDESK_TEST_POSTGRES_URL"])
            if (
                base.get_backend_name() != "postgresql"
                or base.database != "caredesk_ci"
                or base.host not in {"127.0.0.1", "localhost"}
            ):
                pytest.fail("PostgreSQL tests require the dedicated local caredesk_ci database")
            admin = create_engine(base)
            schema = "test_shared_" + uuid4().hex
            with admin.begin() as conn:
                conn.execute(text(f'CREATE SCHEMA "{schema}"'))
            url = base.update_query_dict({"options": f"-csearch_path={schema}"}).render_as_string(hide_password=False)
        else:
            url = "sqlite:///" + (tmp_path / "shared_stores.sqlite3").as_posix()

        monkeypatch.setenv("PATIENT_DATABASE_URL", url)
        monkeypatch.setenv("APPOINTMENT_DATABASE_URL", url)
        monkeypatch.setenv("PENDING_ACTION_DATABASE_URL", url)
        monkeypatch.setenv("HANDOFF_DATABASE_URL", url)
        yield url
    finally:
        for cache in (pending_module._ENGINES, handoff_module._ENGINES):
            engine = cache.pop(url, None)
            if engine is not None:
                engine.dispose()
        if admin is not None:
            if schema is not None:
                with admin.begin() as conn:
                    conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
            admin.dispose()


def test_patient_history_and_offline_cleanup(shared_store_url, monkeypatch, tmp_path):
    from patient_accounts import PatientAccount, initialize_database, make_engine, session_factory
    from support.chat_history import owned_chats, purge_chats, save_turn, transcript
    from utils.session import make_thread_id

    engine = make_engine(shared_store_url)
    initialize_database(engine)
    pg = engine.dialect.name == "postgresql"
    monkeypatch.setenv("CHECKPOINT_DATABASE_URL", make_url(shared_store_url).set(
        drivername="postgresql").render_as_string(hide_password=False) if pg else "")
    monkeypatch.setenv("CHECKPOINT_DB_PATH", str(tmp_path / "shared_stores.sqlite3"))
    tables = ("checkpoint_writes", "checkpoint_blobs", "checkpoints") if pg else ("writes", "checkpoints")
    key = make_thread_id(12345678, "owned")
    with engine.begin() as conn:
        for table in tables:
            conn.execute(text(f"CREATE TABLE {table} (thread_id TEXT)"))
            conn.execute(text(f"INSERT INTO {table} VALUES (:key), ('untouched')"), {"key": key})
    with session_factory(engine)() as db:
        patient = PatientAccount(full_name="Synthetic", email="history@example.test",
                                 patient_id="12345678", password_hash="x", password_salt="x")
        db.add(patient)
        db.commit()
        save_turn(db, patient.id, "owned", "Hello", [{"type": "ai", "content": "Welcome"}])
        chat = db.scalar(owned_chats(patient.id))
        assert [m["content"] for m in transcript(db, chat)] == ["Hello", "Welcome"]
        assert purge_chats(db, patient)
        db.commit()
        assert db.scalar(owned_chats(patient.id)) is None
        for table in tables:
            assert db.execute(text(f"SELECT thread_id FROM {table}")).all() == [("untouched",)]
    engine.dispose()


def test_init_all_stores_is_idempotent_across_backends(shared_store_url):
    first = init_all_stores()
    second = init_all_stores()
    assert first == second
    assert all(status == "initialized" for status in second.values())


def test_pending_actions_atomic_concurrent_claim_and_replay_guard(shared_store_url):
    thread_ref = "pg-concurrent-thread"
    payload = {"doctor_name": "kevin anderson", "desired_date": "28-12-2026 10:00"}

    action, created = pending_module.create_pending_action(thread_ref, "book", payload)
    assert created is True

    barrier = threading.Barrier(2)

    def attempt_claim(_idx: int):
        barrier.wait()
        return pending_module.claim_pending_action(thread_ref)

    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(pool.map(attempt_claim, range(2)))

    winners = [claim for claim in claims if claim is not None]
    assert len(winners) == 1
    assert winners[0]["action_id"] == action["action_id"]
    assert pending_module.finish_pending_action(action["action_id"], "executed", "Successfully done") is True

    replay, replay_created = pending_module.create_pending_action(thread_ref, "book", payload)
    assert replay_created is False
    assert replay["status"] == "executed"

    future_cutoff = int((datetime.now(timezone.utc) + timedelta(minutes=5)).timestamp())
    assert pending_module.purge_terminal_pending_actions(future_cutoff) == 1


def test_handoffs_lifecycle_and_retention_across_backends(shared_store_url):
    case = handoff_module.create_handoff_case(
        [{"role": "human", "content": "Reach me at patient@example.test or 01012345678"}],
        "human_requested",
        thread_ref="pg-handoff-thread",
    )
    fetched = handoff_module.get_handoff_case(case["case_id"])
    assert fetched is not None
    assert "[REDACTED_EMAIL]" in fetched["summary"]
    assert "patient@example.test" not in fetched["summary"]

    listed = handoff_module.list_pending_handoffs()
    assert any(row["case_id"] == case["case_id"] for row in listed)

    with pytest.raises(ValueError, match="Invalid handoff status transition"):
        handoff_module.update_handoff_status(case["case_id"], "resolved")

    assert handoff_module.update_handoff_status(case["case_id"], "acknowledged") is True
    assert handoff_module.update_handoff_status(case["case_id"], "resolved") is True
    assert handoff_module.list_pending_handoffs() == []

    future_iso = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(timespec="seconds")
    assert handoff_module.purge_closed_handoffs(future_iso) == 1
    assert handoff_module.get_handoff_case(case["case_id"]) is None
