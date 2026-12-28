"""Dry-run validation, DST/parsing rules, protected preview and CLI checks (US2)."""

from collections import Counter
from contextlib import closing
import csv
from datetime import UTC, datetime
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from deployment.rehearsal.database import migrate
from deployment.rehearsal.import_batch import BatchError, apply_batch
from deployment.rehearsal.manifest import (
    ManifestError,
    Source,
    digest_document,
    sign_manifest,
    verify_manifest,
)
from deployment.rehearsal.people import patient_number
from deployment.rehearsal.preview import preview_batch
from deployment.rehearsal.schedule import local_start, occupancy
from deployment.rehearsal.schema import authorize, seed_workspace
from deployment.rehearsal.sources import LegacyRow, SourceError, file_digest, read_inventory
from deployment.rehearsal.validate import compile_plan
from fixtures.reference_snapshots import FIXTURE


ACTOR = UUID("7f7b8cc2-3431-4500-9359-5640e8cc57a0")
CLINIC_A = UUID("10000000-0000-4000-8000-000000000001")
BRANCH_A = UUID("20000000-0000-4000-8000-000000000001")
CLINIC_B = UUID("10000000-0000-4000-8000-000000000002")
BRANCH_B = UUID("20000000-0000-4000-8000-000000000002")
DOC_A = "30000000-0000-4000-8000-000000000001"
DOC_B = "30000000-0000-4000-8000-000000000002"
DOC_SHARED = "30000000-0000-4000-8000-000000000003"
KEY = b"preview-synthetic-authentication-key-at-least-32-bytes"
REVISION = "preview-rev-1"
SCRATCH_BASE = Path(__file__).resolve().parents[2] / "dev" / "test-artifacts" / "pytest"


def _source(
    source_id: str,
    installation: str,
    domain: str,
    relation: str,
    backend: str,
    clinic: UUID,
    branch: UUID,
    digest: str = "a" * 64,
    *,
    period_start: str = "2026-04-01T00:00:00Z",
    period_end: str = "2026-12-01T00:00:00Z",
) -> dict:
    return {
        "id": source_id,
        "installation": installation,
        "domain": domain,
        "relation": relation,
        "backend": backend,
        "authority": f"writer-{installation}",
        "clinic": str(clinic),
        "branch": str(branch),
        "revision": REVISION,
        "zone": "Africa/Cairo",
        "digest": digest,
        "period_start": period_start,
        "period_end": period_end,
    }


def _base_mapping(**overrides) -> dict:
    mapping = {
        "reference_time": "2026-04-20T09:00:00Z",
        "doctors": [
            {
                "id": DOC_A,
                "proof": "fixture-verification-a",
                "assignments": [
                    {
                        "clinic": str(CLINIC_A),
                        "branch": str(BRANCH_A),
                        "legacy_label": "Fixture Clinician",
                        "active_from": "2026-01-01",
                    }
                ],
            },
            {
                "id": DOC_B,
                "proof": "fixture-verification-b",
                "assignments": [
                    {
                        "clinic": str(CLINIC_B),
                        "branch": str(BRANCH_B),
                        "legacy_label": "Fixture Clinician",
                        "active_from": "2026-01-01",
                    }
                ],
            },
            {
                "id": DOC_SHARED,
                "proof": "fixture-verification-shared",
                "assignments": [
                    {
                        "clinic": str(CLINIC_A),
                        "branch": str(BRANCH_A),
                        "legacy_label": "Fixture Shared Clinician",
                        "active_from": "2026-01-01",
                    },
                    {
                        "clinic": str(CLINIC_B),
                        "branch": str(BRANCH_B),
                        "legacy_label": "Fixture Shared Clinician",
                        "active_from": "2026-01-01",
                    },
                ],
            },
        ],
        "services": [
            {
                "clinic": str(CLINIC_A),
                "branch": str(BRANCH_A),
                "specialty": "general_dentist",
                "duration_minutes": 30,
                "buffer_before_minutes": 5,
                "buffer_after_minutes": 5,
                "id": "06000000-0000-4000-8000-000000000001",
            },
            {
                "clinic": str(CLINIC_B),
                "branch": str(BRANCH_B),
                "specialty": "general_dentist",
                "duration_minutes": 30,
                "buffer_before_minutes": 5,
                "buffer_after_minutes": 5,
                "id": "06000000-0000-4000-8000-000000000002",
            },
        ],
        "owners": [
            {
                "clinic": str(CLINIC_A),
                "branch": str(BRANCH_A),
                "patient_number": 10000001,
                "proof": "fixture-owner-a",
            },
            {
                "clinic": str(CLINIC_B),
                "branch": str(BRANCH_B),
                "patient_number": 10000002,
                "proof": "fixture-owner-b",
            },
        ],
        "aliases": [],
        "offsets": [],
        "fees": [],
    }
    mapping.update(overrides)
    return mapping


def _signed_manifest(sources: list[dict], mapping: dict, *, valid_until: str = "2037-05-01T00:00:00Z", batch_id: UUID | None = None):
    payload = {
        "version": 1,
        "classification": "synthetic",
        "purpose": "legacy-rehearsal",
        "batch_id": str(batch_id or uuid4()),
        "actor": str(ACTOR),
        "valid_until": valid_until,
        "mapping_revision": "preview-fixture-v1",
        "mapping_digest": digest_document(mapping),
        "reviewer": "synthetic-reviewer",
        "sources": sources,
    }
    return verify_manifest(sign_manifest(payload, KEY), KEY, now=datetime(2026, 4, 20, tzinfo=UTC)), payload


def _setup_target(target):
    migrate(target.migration, target.schema)
    with target.migration.begin() as connection:
        for clinic, branch in ((CLINIC_A, BRANCH_A), (CLINIC_B, BRANCH_B)):
            seed_workspace(connection, clinic, branch)
            authorize(connection, target.import_role, ACTOR, clinic, branch, "import", REVISION)
            authorize(connection, target.audit_role, ACTOR, clinic, branch, "audit", REVISION)
            authorize(connection, target.result_role, ACTOR, clinic, branch, "read", REVISION)


def test_cairo_dst_gap_repeated_hour_and_explicit_offset_resolution():
    mapping = _base_mapping()
    manifest, _ = _signed_manifest([_source("sqlite-b", "fixture-b", "schedule", "appointment_slots", "sqlite", CLINIC_B, BRANCH_B)], mapping)
    sqlite_source = manifest.sources[0]
    gap_row = LegacyRow(sqlite_source, "gap", {"doctor_name": "Fixture Clinician", "specialization": "general_dentist", "starts_at": "2026-04-24T00:30:00", "patient_id": 10000002})
    ambiguous_row = LegacyRow(sqlite_source, "repeat", {"doctor_name": "Fixture Clinician", "specialization": "general_dentist", "starts_at": "2026-10-29T23:30:00", "patient_id": 10000002})

    with pytest.raises(ValueError, match="nonexistent_local_time"):
        local_start(gap_row, None)
    with pytest.raises(ValueError, match="ambiguous_local_time"):
        local_start(ambiguous_row, None)
    with pytest.raises(ValueError, match="invalid_offset"):
        local_start(ambiguous_row, 60)
    with pytest.raises(ValueError, match="invalid_offset"):
        local_start(ambiguous_row, True)  # type: ignore[arg-type]

    _, utc_plus3, offset_plus3 = local_start(ambiguous_row, 180)
    _, utc_plus2, offset_plus2 = local_start(ambiguous_row, 120)
    assert offset_plus3 == 180 and utc_plus3 == datetime(2026, 10, 29, 20, 30, tzinfo=UTC)
    assert offset_plus2 == 120 and utc_plus2 == datetime(2026, 10, 29, 21, 30, tzinfo=UTC)

    plan = compile_plan(manifest, (gap_row, ambiguous_row), mapping)
    by_key = {outcome.row.key: outcome for outcome in plan.outcomes}
    assert by_key["gap"].disposition == "rejected" and by_key["gap"].reason == "nonexistent_local_time" and by_key["gap"].blocks_handover is True
    assert by_key["repeat"].disposition == "rejected" and by_key["repeat"].reason == "ambiguous_local_time" and by_key["repeat"].blocks_handover is True
    assert plan.blocked is True

    resolved_mapping = _base_mapping(offsets=[{"source": "sqlite-b", "key": "repeat", "offset_minutes": 180}])
    resolved_manifest, _ = _signed_manifest([_source("sqlite-b", "fixture-b", "schedule", "appointment_slots", "sqlite", CLINIC_B, BRANCH_B)], resolved_mapping)
    resolved_row = LegacyRow(resolved_manifest.sources[0], "repeat", ambiguous_row.values)
    resolved_plan = compile_plan(resolved_manifest, (resolved_row,), resolved_mapping)
    assert resolved_plan.blocked is False
    assert resolved_plan.outcomes[0].disposition == "imported"
    assert resolved_plan.outcomes[0].records["slot_projection"]["starts_at"] == datetime(2026, 10, 29, 20, 30, tzinfo=UTC)
    assert resolved_plan.outcomes[0].records["slot_projection"]["offset_minutes"] == 180


def test_strict_integer_boolean_and_date_parsing_rules():
    for bad_number in (True, False, 10000001.0, 999999, 100000000, "01000001", " 10000001 ", "10000001.0", "abc"):
        with pytest.raises(ValueError, match="invalid_patient_number"):
            patient_number(bad_number)
    assert patient_number(10000001) == 10000001
    assert patient_number("10000001") == 10000001
    assert patient_number(None) is None
    assert patient_number("") is None

    csv_source = Source(
        id="csv-a", installation="fixture-a", domain="schedule", relation="schedule",
        backend="csv", authority="writer-a", clinic=CLINIC_A, branch=BRANCH_A,
        revision=REVISION, zone="Africa/Cairo", digest="a" * 64,
        period_start=datetime(2026, 4, 1, tzinfo=UTC), period_end=datetime(2026, 12, 1, tzinfo=UTC),
    )
    sql_source = Source(
        id="sqlite-b", installation="fixture-b", domain="schedule", relation="appointment_slots",
        backend="sqlite", authority="writer-b", clinic=CLINIC_B, branch=BRANCH_B,
        revision=REVISION, zone="Africa/Cairo", digest="a" * 64,
        period_start=datetime(2026, 4, 1, tzinfo=UTC), period_end=datetime(2026, 12, 1, tzinfo=UTC),
    )

    for bad_csv in (
        {"is_available": "1", "patient_to_attend": ""},
        {"is_available": "0", "patient_to_attend": "10000001"},
        {"is_available": "yes", "patient_to_attend": ""},
        {"is_available": True, "patient_to_attend": ""},
        {"is_available": "True", "patient_to_attend": "10000001"},
        {"is_available": "False", "patient_to_attend": ""},
    ):
        with pytest.raises(ValueError, match="invalid_occupancy"):
            occupancy(LegacyRow(csv_source, "2", bad_csv))

    with pytest.raises(ValueError, match="invalid_date"):
        local_start(LegacyRow(csv_source, "2", {"date_slot": "2-04-2026 09:00"}), None)
    with pytest.raises(ValueError, match="invalid_date"):
        local_start(LegacyRow(sql_source, "k", {"starts_at": "2026-04-28"}), None)
    with pytest.raises(ValueError, match="invalid_date"):
        local_start(LegacyRow(sql_source, "k", {"starts_at": "2026-04-28T09:00:00+03:00"}), None)


def test_shared_phone_same_name_shared_doctor_overlap_and_orphan_occupied_row():
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    preview_fixture = fixture["cases"]["preview"]
    assert preview_fixture["expected"]["handover_ready"] is False

    mapping = _base_mapping()
    sources = [
        _source("csv-a", "fixture-a", "schedule", "schedule", "csv", CLINIC_A, BRANCH_A),
        _source("sqlite-a-acc", "fixture-a", "accounts", "patient_accounts", "sqlite", CLINIC_A, BRANCH_A),
        _source("sqlite-b", "fixture-b", "schedule", "appointment_slots", "sqlite", CLINIC_B, BRANCH_B),
    ]
    manifest, _ = _signed_manifest(sources, mapping)
    src_by_id = {source.id: source for source in manifest.sources}

    rows = (
        # Two distinct subjects sharing one family phone number remain distinct (zero merges by phone)
        LegacyRow(src_by_id["sqlite-a-acc"], "p-a-1", {"id": 101, "full_name": "Fixture Member One", "email": "one@example.invalid", "phone": "+12025550101", "status": "pending_review", "patient_id": None}),
        LegacyRow(src_by_id["sqlite-a-acc"], "p-a-2", {"id": 102, "full_name": "Fixture Member Two", "email": "two@example.invalid", "phone": "+12025550101", "status": "pending_review", "patient_id": None}),
        # Invalid phone rejected cleanly
        LegacyRow(src_by_id["sqlite-a-acc"], "p-a-bad", {"id": 103, "full_name": "Fixture Bad Phone", "email": "badphone@example.invalid", "phone": "010-not-e164", "status": "pending_review", "patient_id": None}),
        # Same-name professionals in Clinic A and Clinic B resolve to separate doctor UUIDs
        LegacyRow(src_by_id["csv-a"], "2", {"doctor_name": "Fixture Clinician", "specialization": "general_dentist", "date_slot": "28-04-2026 11:00", "is_available": "True", "patient_to_attend": ""}),
        LegacyRow(src_by_id["sqlite-b"], "same-name-b", {"doctor_name": "Fixture Clinician", "specialization": "general_dentist", "starts_at": "2026-04-28T11:00:00", "patient_id": None}),
        # Unmapped clinician label stays rejected (never guessed)
        LegacyRow(src_by_id["csv-a"], "3", {"doctor_name": "Unmapped Clinician", "specialization": "general_dentist", "date_slot": "28-04-2026 12:00", "is_available": "False", "patient_to_attend": "10000001"}),
        # Shared doctor buffered overlap across Clinic A (09:00-09:30 + 5m) and Clinic B (09:30-10:00 + 5m)
        LegacyRow(src_by_id["csv-a"], "4", {"doctor_name": "Fixture Shared Clinician", "specialization": "general_dentist", "date_slot": "28-04-2026 09:00", "is_available": "False", "patient_to_attend": "10000001"}),
        LegacyRow(src_by_id["sqlite-b"], "shared-b", {"doctor_name": "Fixture Shared Clinician", "specialization": "general_dentist", "starts_at": "2026-04-28T09:30:00", "patient_id": None}),
        # Orphan occupied row (10000999 has no proven scoped owner) blocks handover even when dispositions balance
        LegacyRow(src_by_id["sqlite-b"], "orphan-b", {"doctor_name": "Fixture Clinician", "specialization": "general_dentist", "starts_at": "2026-04-28T14:00:00", "patient_id": 10000999}),
        # Cairo DST gap & repeated hour
        LegacyRow(src_by_id["sqlite-b"], "dst-gap", {"doctor_name": "Fixture Clinician", "specialization": "general_dentist", "starts_at": "2026-04-24T00:30:00", "patient_id": None}),
        LegacyRow(src_by_id["sqlite-b"], "dst-repeat", {"doctor_name": "Fixture Clinician", "specialization": "general_dentist", "starts_at": "2026-10-29T23:30:00", "patient_id": 10000002}),
    )

    plan = compile_plan(manifest, rows, mapping)
    by_key = {(o.row.source.id, o.row.key): o for o in plan.outcomes}

    # Shared phone kept separate
    acc1 = by_key["sqlite-a-acc", "p-a-1"]
    acc2 = by_key["sqlite-a-acc", "p-a-2"]
    assert acc1.disposition == "imported" and acc2.disposition == "imported"
    assert acc1.records["account_projection"]["id"] != acc2.records["account_projection"]["id"]
    assert by_key["sqlite-a-acc", "p-a-bad"].disposition == "rejected"
    assert by_key["sqlite-a-acc", "p-a-bad"].reason == "invalid_contact"

    # Same-name clinicians kept separate by clinic proof
    doc_a_slot = by_key["csv-a", "2"].records["slot_projection"]
    doc_b_slot = by_key["sqlite-b", "same-name-b"].records["slot_projection"]
    assert str(doc_a_slot["doctor_id"]) == DOC_A
    assert str(doc_b_slot["doctor_id"]) == DOC_B
    assert by_key["csv-a", "3"].reason == "unproven_doctor" and by_key["csv-a", "3"].blocks_handover is True

    # Shared-doctor buffered intervals across clinics collide and block occupied handover
    assert by_key["csv-a", "4"].reason == "doctor_interval_overlap" and by_key["csv-a", "4"].blocks_handover is True
    assert by_key["sqlite-b", "shared-b"].reason == "doctor_interval_overlap" and by_key["sqlite-b", "shared-b"].blocks_handover is False

    # Orphan occupied row blocks handover even with balanced totals
    assert by_key["sqlite-b", "orphan-b"].reason == "unproven_owner" and by_key["sqlite-b", "orphan-b"].blocks_handover is True
    assert by_key["sqlite-b", "dst-gap"].reason == "nonexistent_local_time" and by_key["sqlite-b", "dst-gap"].blocks_handover is False
    assert by_key["sqlite-b", "dst-repeat"].reason == "ambiguous_local_time" and by_key["sqlite-b", "dst-repeat"].blocks_handover is True
    assert len(plan.outcomes) == len(rows)
    assert plan.blocked is True


def test_duplicates_unverified_aliases_and_conflicting_stores_are_rejected():
    # Conflicting authoritative periods in manifest rejected outright
    overlap_payload = {
        "version": 1, "classification": "synthetic", "purpose": "legacy-rehearsal",
        "batch_id": str(uuid4()), "actor": str(ACTOR), "valid_until": "2037-05-01T00:00:00Z",
        "mapping_revision": "conflict-v1", "reviewer": "synthetic-reviewer",
        "sources": [
            _source("csv-a", "fixture-a", "schedule", "schedule", "csv", CLINIC_A, BRANCH_A, period_start="2026-04-01T00:00:00Z", period_end="2026-04-20T00:00:00Z"),
            _source("sqlite-a", "fixture-a", "schedule", "appointment_slots", "sqlite", CLINIC_A, BRANCH_A, period_start="2026-04-15T00:00:00Z", period_end="2026-05-01T00:00:00Z"),
        ],
    }
    with pytest.raises(ManifestError):
        verify_manifest(sign_manifest(overlap_payload, KEY), KEY, now=datetime(2026, 4, 20, tzinfo=UTC))

    # Duplicate CSV rows without alias proof, duplicate account email, and unverified cross-clinic alias
    mapping = _base_mapping(
        aliases=[
            {"source": "csv-a", "key": "4", "review_ref": "alias-rev-1", "canonical_source": "csv-a", "canonical_key": "2"},
            {"source": "sqlite-b", "key": "bad-alias", "review_ref": "alias-rev-2", "canonical_source": "csv-a", "canonical_key": "2"},
        ],
    )
    # Add conflicting assignment for same clinic/branch/label
    mapping["doctors"].append({
        "id": "30000000-0000-4000-8000-000000000099",
        "proof": "conflicting-proof",
        "assignments": [{
            "clinic": str(CLINIC_A), "branch": str(BRANCH_A),
            "legacy_label": "Ambiguous Doctor", "active_from": "2026-01-01",
        }],
    })
    mapping["doctors"].append({
        "id": "30000000-0000-4000-8000-000000000098",
        "proof": "conflicting-proof-2",
        "assignments": [{
            "clinic": str(CLINIC_A), "branch": str(BRANCH_A),
            "legacy_label": "Ambiguous Doctor", "active_from": "2026-01-01",
        }],
    })
    sources = [
        _source("csv-a", "fixture-a", "schedule", "schedule", "csv", CLINIC_A, BRANCH_A),
        _source("sqlite-b", "fixture-b", "schedule", "appointment_slots", "sqlite", CLINIC_B, BRANCH_B),
        _source("sqlite-acc", "fixture-a", "accounts", "patient_accounts", "sqlite", CLINIC_A, BRANCH_A),
    ]
    manifest, _ = _signed_manifest(sources, mapping)
    s = {src.id: src for src in manifest.sources}
    rows = (
        LegacyRow(s["csv-a"], "2", {"doctor_name": "Fixture Clinician", "specialization": "general_dentist", "date_slot": "28-04-2026 09:00", "is_available": "False", "patient_to_attend": "10000001"}),
        # Exact duplicate WITHOUT alias proof collides with row 2 -> both rejected as overlap; test separate slot for alias
        LegacyRow(s["csv-a"], "4", {"doctor_name": "Fixture Clinician", "specialization": "general_dentist", "date_slot": "28-04-2026 09:00", "is_available": "False", "patient_to_attend": "10000001"}),
        LegacyRow(s["csv-a"], "5", {"doctor_name": "Fixture Clinician", "specialization": "general_dentist", "date_slot": "28-04-2026 11:00", "is_available": "True", "patient_to_attend": ""}),
        LegacyRow(s["csv-a"], "6", {"doctor_name": "Fixture Clinician", "specialization": "general_dentist", "date_slot": "28-04-2026 11:00", "is_available": "True", "patient_to_attend": ""}),
        LegacyRow(s["csv-a"], "7", {"doctor_name": "Ambiguous Doctor", "specialization": "general_dentist", "date_slot": "28-04-2026 13:00", "is_available": "False", "patient_to_attend": "10000001"}),
        # Cross-clinic alias pointing from B -> A must be rejected
        LegacyRow(s["sqlite-b"], "bad-alias", {"doctor_name": "Fixture Clinician", "specialization": "general_dentist", "starts_at": "2026-04-28 09:00:00", "patient_id": 10000001}),
        # Duplicate normalized email in same clinic rejected
        LegacyRow(s["sqlite-acc"], "acc-1", {"id": 1, "full_name": "Dup One", "email": "Dup@Example.invalid", "phone": None, "status": "pending_review", "patient_id": None}),
        LegacyRow(s["sqlite-acc"], "acc-2", {"id": 2, "full_name": "Dup Two", "email": "dup@example.invalid", "phone": None, "status": "pending_review", "patient_id": None}),
    )
    plan = compile_plan(manifest, rows, mapping)
    by_key = {(o.row.source.id, o.row.key): o for o in plan.outcomes}
    assert by_key["csv-a", "2"].disposition == "imported"
    assert by_key["csv-a", "4"].disposition == "approved_alias" and by_key["csv-a", "4"].reason == "verified_alias"
    assert by_key["csv-a", "5"].disposition == "rejected" and by_key["csv-a", "5"].reason == "doctor_interval_overlap"
    assert by_key["csv-a", "6"].disposition == "rejected" and by_key["csv-a", "6"].reason == "doctor_interval_overlap"
    assert by_key["csv-a", "7"].disposition == "rejected" and by_key["csv-a", "7"].reason == "unproven_doctor" and by_key["csv-a", "7"].blocks_handover is True
    assert by_key["sqlite-b", "bad-alias"].disposition == "rejected" and by_key["sqlite-b", "bad-alias"].reason == "unverified_alias"
    assert by_key["sqlite-acc", "acc-1"].reason == "duplicate_account"
    assert by_key["sqlite-acc", "acc-2"].reason == "duplicate_account"


def test_preview_requires_fresh_evidence_audit_and_cli_outputs_redacted_ar_en(rehearsal_postgres):
    target = rehearsal_postgres
    _setup_target(target)

    scratch = SCRATCH_BASE / f"preview-cli-{uuid4().hex[:12]}"
    scratch.mkdir(parents=True)
    try:
        csv_path = scratch / "schedule_a.csv"
        sqlite_path = scratch / "legacy_b.sqlite3"
        with csv_path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=("doctor_name", "specialization", "date_slot", "is_available", "patient_to_attend"))
            writer.writeheader()
            writer.writerow({"doctor_name": "Fixture Shared Clinician", "specialization": "general_dentist", "date_slot": "28-04-2026 09:00", "is_available": "False", "patient_to_attend": "10000001"})
            writer.writerow({"doctor_name": "Secret Clinician Name", "specialization": "general_dentist", "date_slot": "28-04-2026 10:00", "is_available": "True", "patient_to_attend": ""})
        with closing(sqlite3.connect(sqlite_path)) as db, db:
            db.execute("CREATE TABLE appointment_slots (doctor_name TEXT NOT NULL, specialization TEXT NOT NULL, starts_at TEXT NOT NULL, patient_id INTEGER, PRIMARY KEY (doctor_name, starts_at))")
            db.execute("INSERT INTO appointment_slots VALUES (?, ?, ?, ?)", ("Fixture Shared Clinician", "general_dentist", "2026-04-28 09:30:00", None))
            db.execute("INSERT INTO appointment_slots VALUES (?, ?, ?, ?)", ("Fixture Clinician", "general_dentist", "2026-04-28 14:00:00", 10000999))
            db.execute("INSERT INTO appointment_slots VALUES (?, ?, ?, ?)", ("Fixture Clinician", "general_dentist", "2026-10-29 23:30:00", 10000002))

        csv_hash = file_digest(csv_path)
        sql_hash = file_digest(sqlite_path)
        mapping = _base_mapping()
        sources = [
            _source("csv-a", "fixture-a", "schedule", "schedule", "csv", CLINIC_A, BRANCH_A, digest=csv_hash),
            _source("sqlite-b", "fixture-b", "schedule", "appointment_slots", "sqlite", CLINIC_B, BRANCH_B, digest=sql_hash),
        ]
        manifest, payload = _signed_manifest(sources, mapping)

        key_path = scratch / "rehearsal.key"
        key_path.write_text(KEY.hex(), encoding="utf-8")
        manifest_path = scratch / "manifest.json"
        manifest_path.write_text(json.dumps(sign_manifest(payload, KEY)), encoding="utf-8")
        mapping_path = scratch / "mapping.json"
        mapping_path.write_text(json.dumps(mapping), encoding="utf-8")
        config_path = scratch / "config.json"
        config_path.write_text(json.dumps({
            "key": "rehearsal.key",
            "manifest": "manifest.json",
            "mapping": "mapping.json",
            "files": {"csv-a": "schedule_a.csv", "sqlite-b": "legacy_b.sqlite3"},
            "target_url": target.importer.url.render_as_string(hide_password=False),
            "audit_url": target.audit.url.render_as_string(hide_password=False),
        }), encoding="utf-8")

        def run_cli(*args: str) -> subprocess.CompletedProcess:
            return subprocess.run(
                [sys.executable, "-m", "deployment.rehearsal", "--scratch", str(scratch), "--config", "config.json", *args],
                capture_output=True, text=True, check=False,
            )

        # English & Arabic protected CLI preview
        en_run = run_cli("--output", "preview-en.json", "--locale", "en")
        ar_run = run_cli("--output", "preview-ar.json", "--locale", "ar")
        assert en_run.returncode == 0 and "rehearsal_evidence_recorded correlation=" in en_run.stdout
        assert ar_run.returncode == 0 and "rehearsal_evidence_recorded correlation=" in ar_run.stdout

        en_doc = json.loads((scratch / "preview-en.json").read_text(encoding="utf-8"))
        ar_doc = json.loads((scratch / "preview-ar.json").read_text(encoding="utf-8"))
        assert en_doc["handover_ready"] is False and ar_doc["handover_ready"] is False
        assert en_doc["review_digest"] == ar_doc["review_digest"]

        # Verify zero private/raw source leaks in both locales and stdout
        combined_text = json.dumps(en_doc, ensure_ascii=False) + json.dumps(ar_doc, ensure_ascii=False) + en_run.stdout + ar_run.stdout
        for forbidden in ("Secret Clinician Name", "Fixture Shared Clinician", "10000999", "10000001", "10000002"):
            assert forbidden not in combined_text

        en_issues = {issue["code"]: issue["text"] for scope in en_doc["scopes"] for issue in scope["issues"]}
        ar_issues = {issue["code"]: issue["text"] for scope in ar_doc["scopes"] for issue in scope["issues"]}
        assert en_issues["unproven_owner"] == "Patient ownership needs proof"
        assert ar_issues["unproven_owner"] == "ارتباط الموعد بالمريض يحتاج إلى إثبات"
        assert en_issues["ambiguous_local_time"] == "Local time needs an offset"
        assert ar_issues["ambiguous_local_time"] == "الوقت المحلي يحتاج إلى فرق توقيت محدد"
        assert en_issues["doctor_interval_overlap"] == "Doctor schedule overlaps"
        assert ar_issues["doctor_interval_overlap"] == "تداخل في جدول الطبيب"
        assert all(scope["exception_owner"] == "synthetic-reviewer" for scope in en_doc["scopes"])

        # Blocked or unapproved apply via CLI fails safely with opaque correlation and leaves no output file
        wrong_digest = run_cli("--output", "apply-wrong.json", "--apply", "--review-digest", "0" * 64)
        assert wrong_digest.returncode == 1 and "rehearsal_unavailable correlation=" in wrong_digest.stdout
        assert not (scratch / "apply-wrong.json").exists()
        wrong_corr = wrong_digest.stdout.strip().split("correlation=")[1]
        blocked_apply = run_cli("--output", "apply-blocked.json", "--apply", "--review-digest", en_doc["review_digest"])
        assert blocked_apply.returncode == 1 and "rehearsal_unavailable correlation=" in blocked_apply.stdout
        assert not (scratch / "apply-blocked.json").exists()

        # Verify exact zero source/target mutation and independent audit records
        assert file_digest(csv_path) == csv_hash
        assert file_digest(sqlite_path) == sql_hash
        with target.migration.connect() as connection:
            assert connection.scalar(text("SELECT count(*) FROM rehearsal_batch")) == 0
            assert connection.scalar(text("SELECT count(*) FROM row_disposition")) == 0
            assert connection.scalar(text("SELECT count(*) FROM slot_projection")) == 0
            assert connection.scalar(text("SELECT count(*) FROM audit_logs WHERE action = 'preview' AND result = 'allow'")) == 4
            assert connection.scalar(text("SELECT count(*) FROM audit_logs WHERE request_id = :rid AND result = 'deny' AND reason_code = 'not_ready'"), {"rid": UUID(wrong_corr)}) == 1

        # Audit outage prevents releasing preview evidence
        plan = compile_plan(manifest, read_inventory(manifest, {"csv-a": csv_path, "sqlite-b": sqlite_path}), mapping)
        with target.migration.begin() as connection:
            connection.exec_driver_sql(f"REVOKE INSERT ON audit_logs FROM {target.audit_role}")
        with pytest.raises(RuntimeError, match="audit_unavailable"):
            preview_batch(target.importer, target.audit, plan)
        with target.migration.begin() as connection:
            connection.exec_driver_sql(f"GRANT INSERT ON audit_logs TO {target.audit_role}")

        # Stale/missing mapping digest and expired manifest rejected
        stale_mapping = {**mapping, "reference_time": "2026-04-21T09:00:00Z"}
        with pytest.raises(ManifestError):
            compile_plan(manifest, read_inventory(manifest, {"csv-a": csv_path, "sqlite-b": sqlite_path}), stale_mapping)
        expired_payload = {**payload, "valid_until": "2020-01-01T00:00:00Z"}
        with pytest.raises(ManifestError):
            verify_manifest(sign_manifest(expired_payload, KEY), KEY)

        # Mutated source fails closed with source_changed before preview/apply
        csv_path.write_text(csv_path.read_text(encoding="utf-8") + "extra\n", encoding="utf-8")
        with pytest.raises(SourceError, match="source_changed"):
            read_inventory(manifest, {"csv-a": csv_path, "sqlite-b": sqlite_path})
        mutated_run = run_cli("--output", "after-mutation.json")
        assert mutated_run.returncode == 1 and not (scratch / "after-mutation.json").exists()
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
