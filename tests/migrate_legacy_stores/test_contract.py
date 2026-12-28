"""Signed manifest, scoped audit and caller-visible error boundaries."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import text

from deployment.rehearsal.database import migrate
from deployment.rehearsal.evidence import record_decision
from deployment.rehearsal.manifest import ManifestError, sign_manifest, verify_manifest
from deployment.rehearsal.schema import authorize, seed_workspace


NOW = datetime(2026, 4, 20, tzinfo=UTC)
KEY = b"a-synthetic-test-key-at-least-32-bytes"


def payload():
    return {
        "version": 1, "classification": "synthetic", "purpose": "legacy-rehearsal",
        "batch_id": str(uuid4()), "actor": str(uuid4()), "valid_until": "2026-05-01T00:00:00Z",
        "mapping_revision": "fixture-v1", "reviewer": "fixture-reviewer",
        "sources": [{
            "id": "fixture-csv", "installation": "fixture-a", "domain": "schedule",
            "relation": "schedule", "backend": "csv", "authority": "fixture-writer-a",
            "clinic": str(uuid4()), "branch": str(uuid4()), "revision": "revision-one",
            "zone": "Africa/Cairo", "digest": "1" * 64,
            "period_start": "2026-04-01T00:00:00Z", "period_end": "2026-05-01T00:00:00Z",
        }],
    }


def test_manifest_rejects_changed_digest_absent_scope_and_overlapping_authority():
    first = payload()
    signed = sign_manifest(first, KEY)
    manifest = verify_manifest(signed, KEY, now=NOW)
    assert manifest.sources[0].revision == "revision-one"
    changed = payload()
    changed_sign = sign_manifest(changed, KEY)
    changed_sign["manifest"]["sources"][0]["digest"] = "2" * 64
    with pytest.raises(ManifestError, match="invalid_manifest"):
        verify_manifest(changed_sign, KEY, now=NOW)
    missing = payload()
    del missing["sources"][0]["branch"]
    with pytest.raises(ManifestError, match="invalid_manifest"):
        verify_manifest(sign_manifest(missing, KEY), KEY, now=NOW)
    overlap = payload()
    overlap["sources"].append(dict(overlap["sources"][0], id="other-csv", authority="other-writer"))
    with pytest.raises(ManifestError, match="invalid_manifest"):
        verify_manifest(sign_manifest(overlap, KEY), KEY, now=NOW)


def test_denial_is_independent_and_audit_error_is_generic(rehearsal_postgres):
    target = rehearsal_postgres
    migrate(target.migration, target.schema)
    actor, clinic, branch = [uuid4() for _ in range(3)]
    with target.migration.begin() as connection:
        seed_workspace(connection, clinic, branch)
        authorize(connection, target.audit.url.username, actor, clinic, branch, "audit", "current")
    with pytest.raises(RuntimeError, match="batch failure"):
        with target.importer.begin():
            record_decision(target.audit, actor=actor, request_id=uuid4(), action="apply", result="deny", reason="scope_unavailable")
            raise RuntimeError("batch failure")
    with target.migration.connect() as connection:
        stored = connection.execute(text("SELECT clinic_id, branch_id, result, reason_code FROM audit_logs")).one()
        assert tuple(stored) == (None, None, "deny", "scope_unavailable")
    with pytest.raises(RuntimeError, match="audit_unavailable"):
        record_decision(target.result, actor=actor, request_id=uuid4(), action="apply", result="deny", reason="scope_unavailable")
