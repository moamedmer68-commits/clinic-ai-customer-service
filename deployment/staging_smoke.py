"""Container-only synthetic staging checks: import, restart, PostgreSQL restore."""
import json
import os
import shutil
import sys
import urllib.request
from pathlib import Path

from sqlalchemy import select, func
from sqlalchemy.engine import make_url
from toolkit import appointment_store as store
from deployment.import_appointment_schedule import read_rows
from patient_accounts import PatientAccount, make_engine

ROOT = Path("/app/runtime-data")
EMAIL = "staging-smoke@example.test"
PASSWORD = "synthetic-staging-pass-123"


def check_target():
    url = make_url(os.environ["APPOINTMENT_DATABASE_URL"])
    if (os.getenv("CAREDESK_SYNTHETIC_STAGING") != "1" or
            url.get_backend_name() != "postgresql" or url.host != "db" or
            url.database != "caredesk_staging" or
            os.environ["PATIENT_DATABASE_URL"] != os.environ["APPOINTMENT_DATABASE_URL"]):
        raise RuntimeError("Only the dedicated synthetic staging target is allowed")
    return url


def request(path, data=None, token=None, frontend=False):
    host = "http://frontend/api" if frontend else "http://127.0.0.1:8003"
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(host + path, headers=headers,
                                 data=json.dumps(data).encode() if data is not None else None)
    with urllib.request.urlopen(req, timeout=10) as response:
        return json.load(response)


def seed(url):
    schedule = ROOT / "schedule.csv"
    if schedule.exists():
        raise RuntimeError("Refusing to seed existing staging data")
    shutil.copyfile("/staging-fixtures/doctor_availability_phase25.csv", schedule)
    rows = read_rows(schedule)
    assert len(rows) == 2960
    engine = make_engine(url.render_as_string(hide_password=False))
    try:
        store.initialize(engine)
        store.import_initial_slots(engine, rows)
        account = request("/patients/register", {
            "full_name": "Synthetic Staging", "email": EMAIL, "password": PASSWORD
        }, frontend=True)
        token = account["access_token"]
        patient = int(account["patient"]["patient_id"])
        row = next(r for r in rows if r["patient_id"] is None)
        when = row["starts_at"].strftime("%d-%m-%Y %H:%M")
        assert store.book(engine, row["doctor_name"], when, patient)
        assert not store.book(engine, row["doctor_name"], when, patient)
        assert int(request("/patients/me", token=token, frontend=True)["patient"]["patient_id"]) == patient
        print("STAGING_IMPORT_AND_AUTH_PASS", len(rows))
    finally:
        engine.dispose()


def verify_database(url):
    engine = make_engine(url.render_as_string(hide_password=False))
    try:
        with engine.connect() as conn:
            patient = conn.execute(select(PatientAccount.patient_id).where(PatientAccount.email == EMAIL)).scalar_one()
            assert conn.scalar(select(func.count()).select_from(store.slots)) == 2960
            assert conn.scalar(select(func.count()).select_from(store.slots).where(
                store.slots.c.patient_id == int(patient))) == 1
            return int(patient)
    finally:
        engine.dispose()


def main():
    url = check_target()
    mode = sys.argv[1]
    if mode == "seed":
        seed(url)
    elif mode == "restart":
        patient = verify_database(url)
        account = request("/patients/login", {"email": EMAIL, "password": PASSWORD}, frontend=True)
        assert int(account["patient"]["patient_id"]) == patient
        assert int(request("/patients/me", token=account["access_token"], frontend=True)["patient"]["patient_id"]) == patient
        print("STAGING_RESTART_AND_PERSISTENCE_PASS")
    elif mode == "restore":
        assert verify_database(url) == verify_database(url.set(database="caredesk_staging_restore"))
        print("POSTGRES_DUMP_RESTORE_PASS")
    else:
        raise ValueError("Unknown smoke mode")


if __name__ == "__main__":
    main()
