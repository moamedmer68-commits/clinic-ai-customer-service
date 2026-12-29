import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from tests.tenancy.fixtures.withdrawal import membership_state
from tests.tenancy.test_roster import roster
from tests.tenancy.test_workplaces import bearer


def test_failed_change_evidence_rolls_back_and_recovery_correlates(directory, directory_client, caplog):
    member, _ = directory.grants["doctor", 0]
    path = roster(directory.clinic_a, directory.a_east)
    auth = bearer(directory.doctor_token)
    with directory.postgres.writer.begin() as db:
        db.execute(text("ALTER TABLE audit_logs RENAME TO unavailable_audit_logs"))
    with pytest.raises(DBAPIError):
        membership_state(directory, member, "suspended", "failed-change")
    outage = directory_client.get(path, headers={**auth, "X-Request-ID": "lost-evidence"})
    assert outage.status_code == 503 and "items" not in outage.json()
    assert "lost-evidence" in [getattr(item, "request_id", None) for item in caplog.records]
    with directory.postgres.writer.begin() as db:
        db.execute(text("ALTER TABLE unavailable_audit_logs RENAME TO audit_logs"))
        assert db.scalar(text("SELECT status FROM clinic_memberships WHERE id = :id"), {"id": member}) == "active"
    assert directory_client.get(path, headers={**auth, "X-Request-ID": "restored-read"}).status_code == 200
    membership_state(directory, member, "suspended", "verified-change")
    assert directory_client.get(path, headers={**auth, "X-Request-ID": "restored-denial"}).status_code == 404
    with directory.postgres.migration.connect() as db:
        evidence = db.execute(text(
            "SELECT request_id, result, action FROM audit_logs WHERE request_id IN "
            "('failed-change','lost-evidence','restored-read','verified-change','restored-denial')"
        )).all()
    assert set(evidence) == {
        ("restored-read", "allow", "roster"), ("verified-change", "allow", "suspension"),
        ("restored-denial", "deny", "roster"),
    }
