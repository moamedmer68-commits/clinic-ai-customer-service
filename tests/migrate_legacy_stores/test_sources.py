"""Source inputs remain unchanged and private credentials stay out of staging rows."""

import hashlib
from pathlib import Path
import sqlite3
from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import URL, create_engine

from deployment.rehearsal.manifest import Source
from deployment.rehearsal.sources import SourceError, postgres_digest, read_legacy_postgres, read_source


LEGACY_READER_PASSWORD = Path(__file__).resolve().parents[2] / ".pytest-tmp-002-db" / "legacy-reader"


def design(path, backend, relation):
    return Source(
        id="fixture", installation="fixture", domain="accounts", relation=relation,
        backend=backend, authority="fixture", clinic=uuid4(), branch=uuid4(), revision="revision-one",
        zone="Africa/Cairo", digest=hashlib.sha256(path.read_bytes()).hexdigest(),
        period_start=datetime(2026, 4, 1, tzinfo=UTC), period_end=datetime(2026, 5, 1, tzinfo=UTC),
    )


def test_csv_keeps_original_values_and_refuses_changed_source(tmp_path):
    path = tmp_path / "source.csv"
    content = b'doctor_name,specialization,date_slot,is_available,patient_to_attend\n"Fixture\nClinician",general_dentist,28-04-2026 09:00,False,10000001\nOther,general_dentist,29-04-2026 09:00,True,\n'
    path.write_bytes(content)
    source = design(path, "csv", "schedule")
    rows = read_source(source, path)
    assert [row.key for row in rows] == ["2", "4"]
    assert rows[0].values["patient_to_attend"] == "10000001"
    assert rows[0].values["doctor_name"] == "Fixture\nClinician"
    assert path.read_bytes() == content
    with pytest.raises(SourceError, match="source_changed"):
        read_source(replace(source, digest="0" * 64), path)


def test_sqlite_reads_approved_columns_without_wal_or_credentials(tmp_path):
    path = tmp_path / "accounts.sqlite3"
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE patient_accounts (id INT, full_name TEXT, email TEXT, phone TEXT, status TEXT, patient_id TEXT, password_hash TEXT)")
        connection.execute("INSERT INTO patient_accounts VALUES (?, ?, ?, ?, ?, ?, ?)", (1, "Fixture", "test@example.invalid", None, "approved", "10000001", "fake-password-hash"))
    source = design(path, "sqlite", "patient_accounts")
    rows = read_source(source, path)
    assert len(rows) == 1 and rows[0].key == "1"
    assert rows[0].values["patient_id"] == "10000001"
    assert "password_hash" not in rows[0].values
    assert hashlib.sha256(path.read_bytes()).hexdigest() == source.digest
    path.with_name(path.name + "-wal").touch()
    with pytest.raises(SourceError, match="source_unavailable"):
        read_source(source, path)


def test_legacy_postgres_reader_uses_restricted_read_only_snapshot(rehearsal_postgres):
    assert LEGACY_READER_PASSWORD.is_file(), "Missing disposable legacy-reader password file"
    secret = LEGACY_READER_PASSWORD.read_text(encoding="utf-8").strip()
    url = URL.create("postgresql+psycopg", "rehearsal_legacy_reader", secret, "caredesk-002-pg", 5432, "caredesk_002_legacy")
    engine = create_engine(url, hide_parameters=True, connect_args={"connect_timeout": 3, "sslmode": "disable"})
    try:
        probe = Source(
            id="pg-b", installation="fixture-b", domain="schedule", relation="appointment_slots",
            backend="postgresql", authority="fixture-writer-b", clinic=uuid4(), branch=uuid4(),
            revision="revision-one", zone="Africa/Cairo", digest="0" * 64,
            period_start=datetime(2026, 4, 1, tzinfo=UTC), period_end=datetime(2026, 5, 1, tzinfo=UTC),
        )
        rows = read_legacy_postgres(probe, engine)
        assert len(rows) == 3
        expected_digest = postgres_digest(rows)
        verified_source = replace(probe, digest=expected_digest)
        verified = read_source(verified_source, engine)
        assert [(r.key, r.values) for r in verified] == [(r.key, r.values) for r in rows]
        assert [row.key for row in verified] == [
            "Fixture Clinician|2026-04-28 09:00:00",
            "Fixture Shared Clinician|2026-04-19 11:00:00",
            "Fixture Shared Clinician|2026-04-28 11:00:00",
        ]
        with pytest.raises(SourceError, match="source_changed"):
            read_source(probe, engine)
        with pytest.raises(SourceError, match="source_unavailable"):
            read_source(verified_source, rehearsal_postgres.result)
    finally:
        engine.dispose()
