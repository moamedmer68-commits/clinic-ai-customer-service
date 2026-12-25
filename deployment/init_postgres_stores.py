"""Idempotent schema initialization for all shared SQLAlchemy stores (G07-01 / G07-02).

Safe to run multiple times against an empty or existing PostgreSQL/SQLite target.
Never modifies or drops existing rows.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from patient_accounts import initialize_database, make_engine
from security_controls import initialize_security_tables
from support import handoff, pending_actions
from toolkit import appointment_store


def init_all_stores() -> dict[str, str]:
    results: dict[str, str] = {}

    patient_url = os.getenv("PATIENT_DATABASE_URL", "").strip()
    if patient_url:
        engine = make_engine(patient_url)
        try:
            initialize_database(engine)
            initialize_security_tables(engine)
            results["patient_and_security"] = "initialized"
        finally:
            engine.dispose()
    else:
        results["patient_and_security"] = "skipped (PATIENT_DATABASE_URL not set)"

    appointment_url = os.getenv("APPOINTMENT_DATABASE_URL", "").strip()
    if appointment_url:
        appt_engine = appointment_store.engine_for(appointment_url)
        appointment_store.initialize(appt_engine)
        results["appointments"] = "initialized"
    else:
        results["appointments"] = "skipped (APPOINTMENT_DATABASE_URL not set)"

    if os.getenv("PENDING_ACTION_DATABASE_URL", "").strip():
        pending_actions._engine()
        results["pending_actions"] = "initialized"
    else:
        results["pending_actions"] = "skipped (PENDING_ACTION_DATABASE_URL not set)"

    if os.getenv("HANDOFF_DATABASE_URL", "").strip():
        handoff._ensure_schema(handoff._engine())
        results["handoffs"] = "initialized"
    else:
        results["handoffs"] = "skipped (HANDOFF_DATABASE_URL not set)"

    return results


def main() -> int:
    for store, status in init_all_stores().items():
        print(f"{store}: {status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
