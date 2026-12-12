"""Explicit one-time CSV import into an empty transactional appointment store."""
import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
from toolkit import appointment_store as store
from toolkit.toolkits import _load_appointments, _csv_lock
from support.pending_actions import ALLOWED_DOCTORS

SPECIALTIES = {"general_dentist", "cosmetic_dentist", "prosthodontist", "pediatric_dentist",
               "emergency_dentist", "oral_surgeon", "orthodontist"}


def read_rows(path):
    with _csv_lock(path):
        data = _load_appointments(path)
    rows = []
    for row in data.itertuples(index=False):
        if row.doctor_name not in ALLOWED_DOCTORS or row.specialization not in SPECIALTIES:
            raise ValueError("Unknown doctor or specialty")
        patient = None
        if not pd.isna(row.patient_to_attend):
            patient = int(row.patient_to_attend)
            if float(row.patient_to_attend) != patient or not 1000000 <= patient <= 99999999:
                raise ValueError("Invalid patient identifier")
        rows.append(dict(doctor_name=row.doctor_name, specialization=row.specialization,
                         starts_at=datetime.strptime(row.date_slot, "%d-%m-%Y %H:%M"), patient_id=patient))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    try:
        rows = read_rows(args.csv)
        if not rows:
            raise ValueError("Empty schedule")
        if args.apply:
            url = os.getenv("APPOINTMENT_DATABASE_URL", "").strip()
            if not url:
                raise ValueError("APPOINTMENT_DATABASE_URL is required")
            engine = store.engine_for(url)
            store.initialize(engine)
            store.import_initial_slots(engine, rows)
        print("IMPORTED" if args.apply else "VALIDATED_ONLY", len(rows))
    except Exception as exc:
        print("IMPORT_FAILED", type(exc).__name__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
