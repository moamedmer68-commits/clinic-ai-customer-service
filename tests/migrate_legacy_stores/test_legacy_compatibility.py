"""Legacy reader compatibility, ambiguous reference rejection, guarded writes and flag-off checks (T038)."""

import csv
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text

from deployment.import_appointment_schedule import read_rows
from deployment.rehearsal.database import migrate, set_scope
from deployment.rehearsal.people import patient_number
from deployment.rehearsal.schema import authorize, batch, doctor, seed_workspace
from deployment.rehearsal.writer import Handover, Member, WriterDenied, WriterFence, initialize_group, sign_handover
import patient_accounts
from support import handoff as handoff_module
from support import pending_actions as pending_module
from toolkit import appointment_store as store
from toolkit.toolkits import (
    AppointmentDataError,
    DATA_ERROR,
    check_availability_by_doctor,
    set_appointment,
)


ROOT = Path(__file__).resolve().parents[2]


def test_prior_fixture_readers_and_current_eight_digit_identifiers(tmp_path, monkeypatch):
    # 1. Patient accounts continue issuing 8-digit patient identifiers accepted by rehearsal validators.
    acct_url = "sqlite:///" + (tmp_path / "accounts.sqlite3").as_posix()
    acct_engine = patient_accounts.make_engine(acct_url)
    try:
        patient_accounts.initialize_database(acct_engine)
        with patient_accounts.session_factory(acct_engine)() as db:
            pending = patient_accounts.create_pending_account(
                db,
                full_name="Synthetic Legacy Patient",
                email="legacy-compat@example.invalid",
                phone="+12025550199",
                password="SyntheticPassword123!",
            )
            assert pending.status == "pending_review" and pending.patient_id is None
            approved = patient_accounts.approve_account(db, pending.id)
            assert approved is not None and approved.status == "approved" and approved.patient_id is not None
            validated = patient_number(approved.patient_id)
            assert 10_000_000 <= validated <= 99_999_999
            _, token = patient_accounts.authenticate_and_create_session(
                db, email="legacy-compat@example.invalid", password="SyntheticPassword123!",
            )
            assert token is not None and patient_accounts.account_for_token(db, token) is not None
    finally:
        acct_engine.dispose()

    # 2. Legacy CSV schedule reader + transactional SQLite appointment store work on current IDs.
    csv_path = tmp_path / "legacy_schedule.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=("date_slot", "specialization", "doctor_name", "is_available", "patient_to_attend"),
        )
        writer.writeheader()
        writer.writerow({
            "date_slot": "28-04-2026 09:00",
            "specialization": "general_dentist",
            "doctor_name": "john doe",
            "is_available": True,
            "patient_to_attend": "",
        })
        writer.writerow({
            "date_slot": "28-04-2026 10:00",
            "specialization": "general_dentist",
            "doctor_name": "john doe",
            "is_available": False,
            "patient_to_attend": str(validated),
        })

    rows = read_rows(csv_path)
    assert len(rows) == 2
    assert rows[0]["patient_id"] is None and rows[1]["patient_id"] == validated

    db_url = "sqlite:///" + (tmp_path / "legacy_appointments.sqlite3").as_posix()
    monkeypatch.setenv("APPOINTMENT_DATABASE_URL", db_url)
    appt_engine = store.engine_for(db_url)
    try:
        store.initialize(appt_engine)
        store.import_initial_slots(appt_engine, rows)
        availability = check_availability_by_doctor.invoke(
            {"desired_date": {"date": "28-04-2026"}, "doctor_name": "john doe"}
        )
        assert "09:00" in availability and "10:00" not in availability
        assert set_appointment.invoke({
            "desired_date": {"date": "28-04-2026 09:00"},
            "id_number": {"id": validated},
            "doctor_name": "john doe",
        }) == "Successfully done"
        # Overwrite refusal guard remains intact
        with pytest.raises(ValueError, match="not empty"):
            store.import_initial_slots(appt_engine, rows)
    finally:
        appt_engine.dispose()


def test_ambiguous_references_and_invalid_legacy_rows_are_rejected(tmp_path):
    def write_csv(name: str, data_rows: list[dict]) -> Path:
        path = tmp_path / name
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(
                stream,
                fieldnames=("date_slot", "specialization", "doctor_name", "is_available", "patient_to_attend"),
            )
            writer.writeheader()
            writer.writerows(data_rows)
        return path

    # Duplicate slot in legacy CSV rejected
    dup_csv = write_csv("dup.csv", [
        {"date_slot": "28-04-2026 09:00", "specialization": "general_dentist", "doctor_name": "john doe", "is_available": True, "patient_to_attend": ""},
        {"date_slot": "28-04-2026 09:00", "specialization": "general_dentist", "doctor_name": "john doe", "is_available": True, "patient_to_attend": ""},
    ])
    with pytest.raises(AppointmentDataError, match="duplicate"):
        read_rows(dup_csv)

    # Unknown doctor rejected by legacy importer
    unknown_doc_csv = write_csv("unknown_doc.csv", [
        {"date_slot": "28-04-2026 09:00", "specialization": "general_dentist", "doctor_name": "ambiguous unknown", "is_available": True, "patient_to_attend": ""},
    ])
    with pytest.raises(ValueError, match="Unknown doctor or specialty"):
        read_rows(unknown_doc_csv)

    # Out-of-range patient identifier rejected
    out_of_range_csv = write_csv("bad_id.csv", [
        {"date_slot": "28-04-2026 09:00", "specialization": "general_dentist", "doctor_name": "john doe", "is_available": False, "patient_to_attend": "999999"},
    ])
    with pytest.raises(ValueError, match="Invalid patient identifier"):
        read_rows(out_of_range_csv)

    # Inconsistent availability vs occupancy rejected
    bad_state_csv = write_csv("bad_state.csv", [
        {"date_slot": "28-04-2026 09:00", "specialization": "general_dentist", "doctor_name": "john doe", "is_available": True, "patient_to_attend": "10000001"},
    ])
    with pytest.raises(AppointmentDataError, match="invariants"):
        read_rows(bad_state_csv)


def test_guarded_old_writes_refuse_csv_fallback_and_fenced_legacy_adapter(tmp_path, monkeypatch, rehearsal_postgres):
    # 1. Missing SQL store refuses silent fallback to legacy CSV.
    csv_path = tmp_path / "untouched.csv"
    original = (
        "date_slot,specialization,doctor_name,is_available,patient_to_attend\n"
        "28-04-2026 09:00,general_dentist,john doe,True,\n"
    )
    csv_path.write_text(original, encoding="utf-8")
    monkeypatch.setenv("APPOINTMENT_CSV_PATH", str(csv_path))
    monkeypatch.setenv("APPOINTMENT_DATABASE_URL", "sqlite:///" + (tmp_path / "uninitialized.sqlite3").as_posix())
    assert set_appointment.invoke({
        "desired_date": {"date": "28-04-2026 09:00"},
        "id_number": {"id": 10000001},
        "doctor_name": "john doe",
    }) == DATA_ERROR
    assert csv_path.read_text(encoding="utf-8") == original

    # 2. Synthetic writer fence blocks legacy adapter writes once target takes ownership.
    target = rehearsal_postgres
    migrate(target.migration, target.schema)
    actor, group_id, batch_id, doctor_id = (uuid4() for _ in range(4))
    member = Member(uuid4(), uuid4(), "compat-rev-1", 0)
    digest = "f" * 64
    with target.migration.begin() as owner:
        seed_workspace(owner, member.clinic, member.branch)
        authorize(owner, target.import_role, actor, member.clinic, member.branch, "import", member.revision)
        authorize(owner, target.import_role, actor, member.clinic, member.branch, "handover", member.revision)
        authorize(owner, target.audit_role, actor, member.clinic, member.branch, "audit", member.revision)
        owner.execute(batch.insert().values(
            id=batch_id, digest=digest, mapping_revision="compat-v1", stage=3,
            verified=True, reconciliation_digest=digest,
        ))
    with target.importer.begin() as conn:
        set_scope(conn, actor, member.clinic, member.branch, member.revision)
        conn.execute(doctor.insert().values(
            id=uuid4(), batch_id=batch_id, clinic_id=member.clinic, branch_id=member.branch,
            doctor_id=doctor_id, proof_digest=digest,
        ))
    initialize_group(target.migration, group_id, (member,))
    key = uuid4().bytes + uuid4().bytes
    fence = WriterFence(target.importer, target.audit, actor, {member.clinic: key})
    now = datetime.now(UTC)
    req = Handover(group_id, batch_id, 0, digest, now - timedelta(minutes=1), now + timedelta(minutes=2), (member,))
    fence.transfer(req, {member.clinic: sign_handover(req, key)})
    with pytest.raises(WriterDenied):
        fence.write(group_id, member, "legacy", uuid4())
    with target.migration.connect() as owner:
        assert owner.scalar(text("SELECT owner FROM writer_fence WHERE id = :g"), {"g": group_id}) == "target"
        assert owner.scalar(text("SELECT count(*) FROM writer_receipt WHERE action = 'legacy'")) == 0


def test_flag_off_application_paths_remain_isolated_from_rehearsal_wiring(tmp_path, monkeypatch):
    # Existing runtime modules have zero rehearsal imports or startup DDL wiring.
    for rel in (
        "main.py",
        "patient_accounts.py",
        "toolkit/toolkits.py",
        "toolkit/appointment_store.py",
        "support/pending_actions.py",
        "support/handoff.py",
    ):
        source_text = (ROOT / rel).read_text(encoding="utf-8")
        assert "deployment.rehearsal" not in source_text, f"Unexpected rehearsal wiring in {rel}"
        assert "002_rehearsal" not in source_text and "004_privacy_restore" not in source_text

    # Pending actions and handoffs keep normal flag-off SQLite behavior without rehearsal config.
    url = "sqlite:///" + (tmp_path / "flag_off.sqlite3").as_posix()
    monkeypatch.setenv("PENDING_ACTION_DATABASE_URL", url)
    monkeypatch.setenv("HANDOFF_DATABASE_URL", url)
    try:
        action, created = pending_module.create_pending_action(
            "compat-thread-1", "book", {"doctor_name": "john doe", "desired_date": "28-04-2026 09:00"},
        )
        assert created is True and action["status"] == "pending"
        case = handoff_module.create_handoff_case(
            [{"role": "human", "content": "Need help please"}], "human_requested", thread_ref="compat-thread-1",
        )
        assert case["status"] == "pending"
    finally:
        for cache in (pending_module._ENGINES, handoff_module._ENGINES):
            eng = cache.pop(url, None)
            if eng is not None:
                eng.dispose()
