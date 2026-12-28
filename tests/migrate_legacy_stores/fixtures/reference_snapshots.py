"""Materialize two disposable, independently prepared fixture reference sets."""

import argparse
from contextlib import closing
import csv
from hashlib import sha256
import json
from pathlib import Path
import sqlite3


FIXTURE = Path(__file__).with_name("rehearsal_cases.json")
CSV_FIELDS = ("doctor_name", "specialization", "date_slot", "is_available", "patient_to_attend")
# Use only the selected migration columns. Legacy credential fields never enter staging.
SQL_FIELDS = {
    "appointment_slots": ("doctor_name", "specialization", "starts_at", "patient_id"),
    "patient_accounts": ("id", "full_name", "email", "phone", "status", "patient_id"),
    "pending_appointment_actions": ("action_id", "status", "expires_at"),
}
SCHEMA = """
CREATE TABLE appointment_slots (
    doctor_name TEXT NOT NULL, specialization TEXT NOT NULL, starts_at TEXT NOT NULL,
    patient_id INTEGER CHECK (patient_id BETWEEN 1000000 AND 99999999),
    PRIMARY KEY (doctor_name, starts_at)
);
CREATE TABLE patient_accounts (
    id INTEGER PRIMARY KEY, full_name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
    phone TEXT, status TEXT NOT NULL, patient_id TEXT UNIQUE
);
CREATE TABLE pending_appointment_actions (
    action_id TEXT PRIMARY KEY, status TEXT NOT NULL, expires_at INTEGER NOT NULL
);
"""


def projected_rows(rows):
    groups = {relation: [] for relation in SQL_FIELDS}
    for row in rows:
        relation = row["relation"]
        if relation == "pending_actions":
            groups["pending_appointment_actions"].append({"action_id": row["source_key"], **row["values"]})
        elif relation in groups:
            groups[relation].append(row["values"])
    return groups


def prepare(path, spreadsheet, groups, *, independent):
    path.mkdir()
    csv_path = path / "schedule.csv"
    db_path = path / "legacy.sqlite3"
    with csv_path.open("x", encoding="utf-8", newline="") as stream:
        if independent:
            records = csv.writer(stream, lineterminator="\n")
            records.writerow(CSV_FIELDS)
            records.writerows(tuple(row[field] for field in CSV_FIELDS) for row in spreadsheet)
        else:
            records = csv.DictWriter(stream, fieldnames=CSV_FIELDS, lineterminator="\n")
            records.writeheader()
            records.writerows(spreadsheet)
    with closing(sqlite3.connect(":memory:" if independent else db_path)) as db:
        with db:
            db.executescript(SCHEMA)
            for relation, fields in SQL_FIELDS.items():
                columns = ", ".join(fields)
                if independent:
                    source = ", ".join(f"json_extract(value, '$.{field}')" for field in fields)
                    db.execute(
                        f"INSERT INTO {relation} ({columns}) SELECT {source} FROM json_each(?)",
                        (json.dumps(groups[relation]),),
                    )
                else:
                    placeholders = ", ".join("?" for _ in fields)
                    db.executemany(
                        f"INSERT INTO {relation} ({columns}) VALUES ({placeholders})",
                        [tuple(row[field] for field in fields) for row in groups[relation]],
                    )
        if independent:
            with closing(sqlite3.connect(db_path)) as file_db:
                db.backup(file_db)


def read_only(path):
    with (path / "schedule.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(CSV_FIELDS):
            raise ValueError("Unexpected CSV header")
        spreadsheet = list(reader)
    db_path = (path / "legacy.sqlite3").resolve().as_uri()
    groups = {}
    with closing(sqlite3.connect(f"{db_path}?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("SQLite reference failed its integrity checks")
        for relation, fields in SQL_FIELDS.items():
            columns = ", ".join(fields)
            groups[relation] = [dict(row) for row in db.execute(f"SELECT {columns} FROM {relation} ORDER BY {columns}")]
    return {"csv": spreadsheet, **groups}


def write_references(destination):
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    if fixture["classification"] != "synthetic-test-definition":
        raise ValueError("Only the checked-in synthetic fixture can be materialized")
    rows = fixture["cases"]["replay"]["rows"]
    spreadsheet = [row["values"] for row in rows if row["source"] == "csv-a"]
    groups = projected_rows(rows)
    destination.mkdir(parents=True)
    for name, independent in (("reference-a", False), ("reference-b", True)):
        prepare(destination / name, spreadsheet, groups, independent=independent)
    report = {"classification": "synthetic-test-definition"}
    for name in ("reference-a", "reference-b"):
        path = destination / name
        observed = read_only(path)
        expected = {
            "csv": spreadsheet,
            **{
                relation: sorted(items, key=lambda item: tuple(item[field] for field in SQL_FIELDS[relation]))
                for relation, items in groups.items()
            },
        }
        if observed != expected:
            raise ValueError(f"{name} disagrees with the synthetic reference ledger")
        canonical = json.dumps(observed, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        report[name] = {
            "counts": {relation: len(items) for relation, items in observed.items()},
            "canonical_sha256": sha256(canonical.encode()).hexdigest(),
            "file_sha256": {file.name: sha256(file.read_bytes()).hexdigest() for file in sorted(path.iterdir())},
        }
    source = (destination / "reference-b" / "legacy.sqlite3").resolve().as_uri()
    with closing(sqlite3.connect(f"{source}?mode=ro", uri=True)) as db:
        pg_sql = "\n".join(db.iterdump()).replace(
            "starts_at TEXT NOT NULL", "starts_at TIMESTAMP WITHOUT TIME ZONE NOT NULL",
        )
    (destination / "reference-postgres.sql").write_text(pg_sql + "\n", encoding="utf-8")
    (destination / "references.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="A new directory under the ignored rehearsal scratch path")
    args = parser.parse_args()
    scratch = Path(__file__).resolve().parents[3] / "dev" / "test-artifacts" / "pytest"
    if not args.destination.resolve().is_relative_to(scratch):
        parser.error("destination must be inside dev/test-artifacts/pytest")
    print(json.dumps(write_references(args.destination), indent=2))
