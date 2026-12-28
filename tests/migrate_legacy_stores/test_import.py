"""Replay, checkpoint, consent boundary and target reconciliation on PostgreSQL."""

import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import text

from deployment.rehearsal.database import migrate, set_scope
from deployment.rehearsal.import_batch import BatchError, RehearsalInterrupted, apply_batch
from deployment.rehearsal.manifest import digest_document, sign_manifest, verify_manifest
from deployment.rehearsal.preview import preview_batch
from deployment.rehearsal.schema import authorize, seed_workspace
from deployment.rehearsal.sources import file_digest, read_inventory
from deployment.rehearsal.validate import compile_plan
from fixtures.reference_snapshots import FIXTURE, prepare, projected_rows


ACTOR = UUID("d3e1c707-57ad-4329-8c76-132adbad16b6")
BATCH = UUID("16e3c33a-d934-4833-ae23-92e4bbdd69bb")
KEY = b"fixture-authentication-key-not-from-an-existing-environment"
REVISION = "revision-initial"


def case_plan(tmp_path: Path):
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    replay = fixture["cases"]["replay"]
    path = tmp_path / "snapshot"
    prepare(path, [r["values"] for r in replay["rows"] if r["source"] == "csv-a"], projected_rows(replay["rows"]), independent=False)
    csv_path, sql_path = path / "schedule.csv", path / "legacy.sqlite3"
    workplaces = {place["installation"]: place for place in fixture["workplaces"]}

    def place(installation):
        return {key: workplaces[installation][key] for key in ("clinic", "branch")}

    mapping = {
        "reference_time": fixture["reference_time_utc"],
        "doctors": [{"id": clinician["id"], "proof": clinician["professional_evidence"], "assignments": [
            {**place(installation), "legacy_label": clinician["display_name"], "active_from": "2026-01-01"}
            for installation in clinician["installations"]]} for clinician in fixture["clinicians"]],
        "services": [{**place(installation), **replay["service_rules"], "specialty": "general_dentist",
                      "id": f"06000000-0000-4000-8000-00000000000{i}"} for i, installation in enumerate(workplaces, 1)],
        "owners": [{**place(owner["installation"]), "patient_number": owner["assigned_patient_number"], "proof": "fixture-owner"}
                   for owner in replay["preexisting_scoped_owners"]],
        "aliases": [{"source": row["source"], "key": row["source_key"], "review_ref": "fixture-alias-review",
                     "canonical_source": row["fixture_alias_proof"]["source"], "canonical_key": row["fixture_alias_proof"]["source_key"]}
                    for row in replay["rows"] if "fixture_alias_proof" in row],
        "fees": [{"source": row["source"], "key": row["source_key"], **row["fixture_price"]}
                 for row in replay["rows"] if "fixture_price" in row],
    }
    authorities = [
        ("csv-a", "fixture-a", "schedule", "schedule", "csv", csv_path),
        ("sqlite-b", "fixture-b", "schedule", "appointment_slots", "sqlite", sql_path),
        ("sqlite-accounts", "fixture-b", "accounts", "patient_accounts", "sqlite", sql_path),
        ("sqlite-intents", "fixture-b", "pending", "pending_actions", "sqlite", sql_path),
    ]
    payload = {
        "version": 1, "classification": "synthetic", "purpose": "legacy-rehearsal", "batch_id": str(BATCH),
        "actor": str(ACTOR), "valid_until": "2037-05-01T00:00:00Z", "mapping_revision": "replay-fixture-v1",
        "mapping_digest": digest_document(mapping), "reviewer": "synthetic-reviewer",
        "sources": [{
            "id": source, "installation": installation, "domain": domain, "relation": relation, "backend": backend,
            "authority": f"authority-{installation}", **place(installation), "revision": REVISION, "zone": fixture["zone"],
            "digest": file_digest(source_path), "period_start": "2026-04-01T00:00:00Z", "period_end": "2026-05-01T00:00:00Z",
        } for source, installation, domain, relation, backend, source_path in authorities],
    }
    manifest = verify_manifest(sign_manifest(payload, KEY), KEY, now=datetime.now(UTC))
    inputs = {source: path for source, _, _, _, _, path in authorities}
    return compile_plan(manifest, read_inventory(manifest, inputs), mapping), inputs, mapping, payload


def setup_plan(target, plan):
    migrate(target.migration, target.schema)
    scopes = list(dict.fromkeys((source.clinic, source.branch) for source in plan.manifest.sources))
    with target.migration.begin() as connection:
        for clinic, branch in scopes:
            seed_workspace(connection, clinic, branch)
            authorize(connection, target.import_role, ACTOR, clinic, branch, "import", REVISION)
            authorize(connection, target.audit_role, ACTOR, clinic, branch, "audit", REVISION)
        authorize(connection, target.result_role, ACTOR, *scopes[0], "read", REVISION)
    return scopes


def test_batch_is_deterministic_concurrent_and_scope_bound(tmp_path, rehearsal_postgres):
    target = rehearsal_postgres
    plan, inputs, _, _ = case_plan(tmp_path)
    scopes = setup_plan(target, plan)
    hashes = {source: file_digest(path) for source, path in inputs.items()}
    report = preview_batch(target.importer, target.audit, plan, locale="ar")
    assert report["handover_ready"] and "Fixture Clinician" not in str(report)
    totals = Counter()
    for scope in report["scopes"]:
        totals.update(scope["dispositions"])
    assert totals == {"imported": 6, "archived": 2, "rejected": 2, "approved_alias": 1, "intentional_exclusion": 1}
    with target.migration.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM rehearsal_batch")) == 0
        assert connection.scalar(text("SELECT count(*) FROM slot_projection")) == 0
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: apply_batch(target.importer, target.audit, plan, report["review_digest"]), range(2)))
    assert results[0]["reconciliation_digest"] == results[1]["reconciliation_digest"]
    assert results[0]["scopes"] == results[1]["scopes"]
    assert {source: file_digest(path) for source, path in inputs.items()} == hashes
    with target.migration.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM row_disposition")) == 12
        assert connection.scalar(text("SELECT count(*) FROM slot_projection")) == 4
        assert connection.scalar(text("SELECT count(*) FROM visit_projection")) == 2
        assert connection.scalar(text("SELECT count(*) FROM visit_history")) == 2
        assert set(connection.scalars(text("SELECT amount_minor FROM visit_projection"))) == {None, 0}
        assert connection.scalar(text("SELECT count(*) FROM account_projection WHERE status = 'pending_review'")) == 1
    with target.result.begin() as connection:
        set_scope(connection, ACTOR, *scopes[1], REVISION)
        assert connection.scalar(text("SELECT count(*) FROM slot_projection")) == 0
        set_scope(connection, ACTOR, *scopes[0], REVISION)
        assert connection.scalar(text("SELECT count(*) FROM slot_projection")) == 2
    with target.migration.begin() as connection:
        connection.execute(text("UPDATE scope_grant SET revision = 'new' WHERE purpose = 'import'"))
    with pytest.raises(BatchError, match="scope_unavailable"):
        preview_batch(target.importer, target.audit, plan)


def test_checkpoint_hides_rows_and_resume_rejects_changed_input(tmp_path, rehearsal_postgres):
    target = rehearsal_postgres
    plan, inputs, mapping, payload = case_plan(tmp_path)
    scopes = setup_plan(target, plan)
    with pytest.raises(RehearsalInterrupted):
        apply_batch(target.importer, target.audit, plan, plan.review_digest, interrupt_after_slots=True)
    with target.migration.connect() as connection:
        assert connection.scalar(text("SELECT stage FROM rehearsal_batch")) == 1
        assert connection.scalar(text("SELECT count(*) FROM slot_projection")) == 4
        assert connection.scalar(text("SELECT count(*) FROM visit_projection")) == 0
    with target.result.begin() as connection:
        set_scope(connection, ACTOR, *scopes[0], REVISION)
        assert connection.scalar(text("SELECT count(*) FROM slot_projection")) == 0
    revised = {**payload, "mapping_revision": "edited-revision"}
    manifest = verify_manifest(sign_manifest(revised, KEY), KEY)
    edited = compile_plan(manifest, read_inventory(manifest, inputs), mapping)
    with pytest.raises(BatchError, match="review_required"):
        apply_batch(target.importer, target.audit, edited, edited.review_digest)
    result = apply_batch(target.importer, target.audit, plan, plan.review_digest)
    assert all(scope["matched"] for scope in result["scopes"])
    with target.migration.connect() as connection:
        assert connection.scalar(text("SELECT stage FROM rehearsal_batch")) == 3
        assert connection.scalar(text("SELECT count(*) FROM visit_history")) == 2
