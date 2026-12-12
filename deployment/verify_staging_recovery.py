"""Disposable, project-local staging recovery rehearsal; never reads runtime data."""
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sqlalchemy import select, func
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph, START, END
from typing_extensions import TypedDict
from patient_accounts import (make_engine, initialize_database, session_factory,
    create_pending_account, approve_account, authenticate_and_create_session, account_for_token)
from security_controls import initialize_security_tables, security_session_factory, write_audit_event, SecurityAuditEvent
from support.handoff import create_handoff_case, get_handoff_case, update_handoff_status
from support.pending_actions import create_pending_action, get_pending_action
from toolkit import appointment_store as store
from deployment.import_appointment_schedule import read_rows

FIXTURES = ROOT / "deployment" / "demo_data"
DATABASES = ("accounts.sqlite3", "appointments.sqlite3", "handoffs.sqlite3",
             "pending.sqlite3", "checkpoints.sqlite3")
FILES = ("faq.json", "schedule.csv")


class CheckpointState(TypedDict):
    message: str


def checkpoint_graph(connection):
    builder = StateGraph(CheckpointState)
    builder.add_node("echo", lambda state: {"message": state["message"]})
    builder.add_edge(START, "echo")
    builder.add_edge("echo", END)
    return builder.compile(checkpointer=SqliteSaver(connection))


def environment(path):
    return {"GEMINI_API_KEY": "", "HANDOFF_DB_PATH": str(path / "handoffs.sqlite3"),
            "PENDING_ACTION_DB_PATH": str(path / "pending.sqlite3"),
            "CHECKPOINT_DB_PATH": str(path / "checkpoints.sqlite3"),
            "APPOINTMENT_DATABASE_URL": "sqlite:///" + (path / "appointments.sqlite3").as_posix(),
            "PATIENT_DATABASE_URL": "sqlite:///" + (path / "accounts.sqlite3").as_posix(),
            "CLINIC_FAQ_PATH": str(path / "faq.json"), "APPOINTMENT_CSV_PATH": str(path / "schedule.csv")}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(source, destination):
    destination.mkdir()
    for name in DATABASES:
        with closing(sqlite3.connect((source / name).as_uri() + "?mode=ro", uri=True)) as src:
            with closing(sqlite3.connect(destination / name)) as dst:
                src.backup(dst)
                if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise RuntimeError("SQLite integrity failure")
    for name in FILES:
        shutil.copyfile(source / name, destination / name)
    manifest = {name: sha(destination / name) for name in DATABASES + FILES}
    (destination / "manifest.json").write_text(json.dumps(manifest, sort_keys=True), encoding="utf-8")


def restore(backup, destination):
    manifest = json.loads((backup / "manifest.json").read_text(encoding="utf-8"))
    if set(manifest) != set(DATABASES + FILES):
        raise ValueError("Invalid backup file list")
    for name, digest in manifest.items():
        if sha(backup / name) != digest:
            raise ValueError("Backup checksum mismatch")
    destination.mkdir()  # refuse an existing target
    for name in manifest:
        shutil.copyfile(backup / name, destination / name)


def seed(path):
    path.mkdir()
    shutil.copyfile(FIXTURES / "clinic_faq_phase25.json", path / "faq.json")
    shutil.copyfile(FIXTURES / "doctor_availability_phase25.csv", path / "schedule.csv")
    with patch.dict(os.environ, environment(path)):
        account_db = make_engine(os.environ["PATIENT_DATABASE_URL"])
        appointment_db = make_engine(os.environ["APPOINTMENT_DATABASE_URL"])
        try:
            initialize_database(account_db)
            initialize_security_tables(account_db)
            with session_factory(account_db)() as db:
                account = create_pending_account(db, full_name="Synthetic Recovery",
                    email="recovery@example.test", phone=None, password="synthetic-recovery-pass")
                account = approve_account(db, account.id)
                patient = int(account.patient_id)
                _, token = authenticate_and_create_session(db, email=account.email, password="synthetic-recovery-pass")
            with security_session_factory(account_db)() as db:
                write_audit_event(db, event_type="synthetic_recovery", request_id="rehearsal")
            store.initialize(appointment_db)
            rows = read_rows(path / "schedule.csv")
            store.import_initial_slots(appointment_db, rows)
            slot = next(row for row in rows if row["patient_id"] is None)
            when = slot["starts_at"].strftime("%d-%m-%Y %H:%M")
            assert store.book(appointment_db, slot["doctor_name"], when, patient)
            case = create_handoff_case([HumanMessage(content="Synthetic support request")], "human_requested")
            assert update_handoff_status(case["case_id"], "acknowledged")
            thread = "synthetic-recovery-thread"
            create_pending_action(thread, "cancel", {"doctor_name": slot["doctor_name"], "date": when})
            with closing(sqlite3.connect(path / "checkpoints.sqlite3", check_same_thread=False)) as conn:
                checkpoint_graph(conn).invoke({"message": "Synthetic checkpoint"}, {"configurable": {"thread_id": thread}})
            return patient, token, slot, case["case_id"], thread, len(rows)
        finally:
            account_db.dispose()
            appointment_db.dispose()


def verify(path, evidence):
    patient, token, slot, case_id, thread, count = evidence
    with patch.dict(os.environ, environment(path)):
        account_db = make_engine(os.environ["PATIENT_DATABASE_URL"])
        appointment_db = make_engine(os.environ["APPOINTMENT_DATABASE_URL"])
        try:
            with session_factory(account_db)() as db:
                assert int(account_for_token(db, token).patient_id) == patient
            with security_session_factory(account_db)() as db:
                assert db.scalar(select(func.count()).select_from(SecurityAuditEvent)) == 1
            with appointment_db.connect() as conn:
                assert conn.scalar(select(func.count()).select_from(store.slots)) == count
                assert conn.scalar(select(store.slots.c.patient_id).where(
                    store.slots.c.doctor_name == slot["doctor_name"],
                    store.slots.c.starts_at == slot["starts_at"])) == patient
            assert get_handoff_case(case_id)["status"] == "acknowledged"
            assert get_pending_action(thread)["operation"] == "cancel"
            with closing(sqlite3.connect(path / "checkpoints.sqlite3", check_same_thread=False)) as conn:
                assert checkpoint_graph(conn).get_state({"configurable": {"thread_id": thread}}).values["message"] == "Synthetic checkpoint"
            assert len(json.loads((path / "faq.json").read_text(encoding="utf-8"))) == 32
            assert len(read_rows(path / "schedule.csv")) == count
        finally:
            account_db.dispose()
            appointment_db.dispose()


def main():
    # Use a disposable directory inside the repository only.
    with tempfile.TemporaryDirectory(prefix=".pytest-tmp-staging-", dir=ROOT) as tmp:
        root = Path(tmp)
        source, backup, recovered = (root / name for name in ("source", "backup", "restored"))
        evidence = seed(source)
        snapshot(source, backup)
        restore(backup, recovered)
        verify(recovered, evidence)
        print("RECOVERY_PASS: 5 SQLite stores, 2 fixture files, 2960 slots, account/session, audit, handoff, pending action and checkpoint")
        try:
            restore(backup, recovered)
        except FileExistsError:
            print("RESTORE_OVERWRITE_REFUSED")
        else:
            raise AssertionError("Existing restore target was accepted")
        with (backup / "faq.json").open("ab") as file:
            file.write(b"corrupted")
        try:
            restore(backup, root / "invalid")
        except ValueError:
            print("CORRUPT_BACKUP_REFUSED")
        else:
            raise AssertionError("Corrupt backup was accepted")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
