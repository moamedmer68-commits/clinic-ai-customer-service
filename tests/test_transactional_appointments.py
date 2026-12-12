from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
import os
import threading
from uuid import uuid4

import pytest
from sqlalchemy import select, create_engine, text
from sqlalchemy.engine import make_url
from toolkit import appointment_store as store
from toolkit.toolkits import (check_availability_by_doctor, check_availability_by_specialization,
    set_appointment, cancel_appointment, reschedule_appointment, DATA_ERROR)
from deployment.import_appointment_schedule import read_rows


@pytest.fixture(params=["sqlite", "postgresql"] if os.getenv("CAREDESK_TEST_POSTGRES_URL") else ["sqlite"])
def database(request, tmp_path, monkeypatch):
    admin = None
    schema = None
    engine = None
    try:
        if request.param == "postgresql":
            base = make_url(os.environ["CAREDESK_TEST_POSTGRES_URL"])
            if (base.get_backend_name() != "postgresql" or base.database != "caredesk_ci"
                    or base.host not in {"127.0.0.1", "localhost"}):
                pytest.fail("PostgreSQL tests require the dedicated local caredesk_ci database")
            admin = create_engine(base)
            schema = "test_" + uuid4().hex
            with admin.begin() as conn:
                conn.execute(text(f'CREATE SCHEMA "{schema}"'))
            url = base.update_query_dict({"options": f"-csearch_path={schema}"}).render_as_string(hide_password=False)
        else:
            url = "sqlite:///" + (tmp_path / "appointments.sqlite3").as_posix()
        monkeypatch.setenv("APPOINTMENT_DATABASE_URL", url)
        engine = store.engine_for(url)
        store.initialize(engine)
        rows = [
            dict(doctor_name="john doe", specialization="general_dentist",
                 starts_at=datetime(2026, 12, 20, hour), patient_id=patient)
            for hour, patient in [(9, None), (10, 12345678), (11, None), (12, 87654321)]
        ]
        store.import_initial_slots(engine, rows)
        yield engine
    finally:
        if engine is not None:
            engine.dispose()
        if admin is not None:
            if schema is not None:
                with admin.begin() as conn:
                    conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
            admin.dispose()


def date(hour):
    return {"date": f"20-12-2026 {hour:02}:00"}


def book_args(hour, patient=12345678):
    return dict(desired_date=date(hour), id_number={"id": patient}, doctor_name="john doe")


def test_tools_use_database_for_all_operations(database):
    query = {"desired_date": {"date": "20-12-2026"}}
    assert "09:00" in check_availability_by_doctor.invoke(dict(query, doctor_name="john doe"))
    assert "john doe" in check_availability_by_specialization.invoke(dict(query, specialization="general_dentist"))
    assert set_appointment.invoke(book_args(9)) == "Successfully done"
    assert "09:00" not in check_availability_by_doctor.invoke(dict(query, doctor_name="john doe"))
    assert cancel_appointment.invoke(dict(date=date(9), id_number={"id": 87654321}, doctor_name="john doe")) != "Successfully cancelled"
    assert cancel_appointment.invoke(dict(date=date(9), id_number={"id": 12345678}, doctor_name="john doe")) == "Successfully cancelled"
    args = dict(old_date=date(10), new_date=date(12), id_number={"id":12345678}, doctor_name="john doe")
    assert reschedule_appointment.invoke(args) == "Not available slots in the desired period"
    with database.connect() as conn:
        assert conn.scalar(select(store.slots.c.patient_id).where(store.slots.c.starts_at == datetime(2026,12,20,10))) == 12345678
    args["new_date"] = date(11)
    assert reschedule_appointment.invoke(args) == "Successfully rescheduled for the desired time"
    with database.connect() as conn:
        assert conn.scalar(select(store.slots.c.patient_id).where(store.slots.c.starts_at == datetime(2026,12,20,11))) == 12345678


def test_concurrent_booking_only_one_wins(database):
    barrier = threading.Barrier(2)
    def attempt(patient):
        barrier.wait()
        return set_appointment.invoke(book_args(9, patient))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, [12345678, 87654321]))
    assert results.count("Successfully done") == 1
    assert results.count("No available appointments for that particular case") == 1


def test_import_fixture_and_refuse_overwrite(database):
    path = Path(__file__).resolve().parents[1] / "deployment/demo_data/doctor_availability_phase25.csv"
    rows = read_rows(path)
    assert len(rows) == 2960
    with pytest.raises(ValueError, match="not empty"):
        store.import_initial_slots(database, rows)


def test_missing_database_schema_does_not_fall_back_to_csv(tmp_path, monkeypatch):
    monkeypatch.setenv("APPOINTMENT_DATABASE_URL", "sqlite:///" + (tmp_path/"missing.sqlite3").as_posix())
    assert set_appointment.invoke(book_args(9)) == DATA_ERROR
