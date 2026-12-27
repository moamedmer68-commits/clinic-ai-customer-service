import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from clinic_platform.audit.writer import record_decision, record_denial
from clinic_platform.tenancy.policy import authorize


def test_allow_and_separate_denial_have_minimal_evidence(directory):
    runtime = directory.postgres.runtime
    with runtime.begin() as db:
        scope = authorize(db, directory.receptionist, "roster", directory.clinic_a, directory.a_east)
        record_decision(db, "audit-allow", "roster", scope)
    with pytest.raises(DBAPIError), runtime.begin() as db:
        db.execute(text("SELECT 1 / 0"))
    record_denial(runtime, "audit-deny", "roster", "not_found", directory.receptionist.actor_id)

    with directory.postgres.migration.connect() as db:
        events = db.execute(text(
            "SELECT result, clinic_id, branch_id, resource_id, request_id, to_jsonb(audit_logs)::text "
            "FROM audit_logs WHERE request_id IN ('audit-allow', 'audit-deny') ORDER BY request_id"
        )).all()
    assert len(events) == 2
    allow, deny = events
    assert allow[:3] == ("allow", directory.clinic_a, directory.a_east)
    assert deny[:4] == ("deny", None, None, None)
    for event in events:
        assert "@" not in event[5]
        assert str(directory.b_east) not in event[5]


def test_evidence_writer_surfaces_unavailable_sink(directory):
    with directory.postgres.writer.begin() as db:
        db.execute(text("ALTER TABLE audit_logs RENAME TO unavailable_audit_logs"))
    with pytest.raises(DBAPIError):
        record_denial(directory.postgres.runtime, "audit-unavailable", "discovery", "unauthorized")
