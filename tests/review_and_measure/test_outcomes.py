from datetime import date
from pathlib import Path
from uuid import uuid4

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text

from main import create_app
from tests.reconcile_clinic_payments.conftest import create_hold, open_checkout, simulate
from tests.run_clinic_shift.conftest import clinic_shift_env, directory_env, identity_postgres, migrate


HEAD = "019_review_and_measure"
PARENT = "018_administer_platform"


def test_migration_linear_and_protected(identity_postgres):
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[2] / "migrations"))
    script = ScriptDirectory.from_config(config)
    assert len(script.get_heads()) == 1
    assert script.get_revision(HEAD).down_revision == PARENT
    migrate(identity_postgres, "upgrade", HEAD)
    with identity_postgres.runtime.begin() as db:
        rows = db.execute(text(
            "SELECT relrowsecurity, relforcerowsecurity, has_table_privilege(oid,'SELECT') "
            "FROM pg_class WHERE oid IN (to_regclass('outcome_review_cases'), to_regclass('outcome_audit'))"
        )).all()
        assert rows == [(True, True, False), (True, True, False)]
    migrate(identity_postgres, "downgrade", PARENT)
    migrate(identity_postgres, "upgrade", HEAD)
    with identity_postgres.runtime.begin() as db:
        db.execute(text("SELECT outcome_denial('unauthorized', 'test-021')"))
    with pytest.raises(RuntimeError, match="Preserve Feature 021"):
        migrate(identity_postgres, "downgrade", PARENT)


def test_default_off(monkeypatch):
    monkeypatch.delenv("OUTCOMES_ENABLED", raising=False)
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/admin/moderation").status_code == 404


def test_verified_review_single_entry_moderation_suppression_and_report(monkeypatch, request):
    for flag in ("PATIENT_PORTAL", "SANDBOX_PAYMENTS", "OUTCOMES", "PROVIDER_DISCOVERY", "LOCAL_DISCOVERY"):
        monkeypatch.setenv(f"{flag}_ENABLED", "true")
    monkeypatch.setenv("SANDBOX_PAYMENTS_SIGNING_SECRET", uuid4().hex)
    env, branches, day = request.getfixturevalue("clinic_shift_env")
    migrate(env.db, "upgrade", "head")
    branch = branches["a1_doc1"]
    hold = create_hold(env, branch, day)
    invoice = open_checkout(env, branch, hold)
    simulate(env, invoice, "captured")
    assert env.call("POST", f"/me/payments/{invoice['id']}/confirm", "patient_p").status_code == 200
    review_path = branch["path"] + f"/appointments/{hold['id']}/review"
    assert env.call("POST", review_path, "patient_p", data={"stars": 4}).status_code == 409
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE appointments SET status = 'completed' WHERE id = :id"), {"id": hold["id"]})
    submitted = env.call("POST", review_path, "patient_p", data={"stars": 4, "comment": "Private synthetic data"})
    assert submitted.status_code == 201, submitted.text
    assert env.call("POST", review_path, "patient_p", data={"stars": 5}).status_code == 409
    case = submitted.json()
    assert case["status"] == "pending"
    moderation = f"/admin/moderation/{case['id']}/decision"
    headers = {"If-Match": '"1"'}
    denied = env.call("POST", moderation, "doctor_1", data={"accept": True, "reason": "eligible"}, headers=headers)
    assert denied.status_code == 403
    accepted = env.call("POST", moderation, "super_admin", data={"accept": True, "reason": "eligible"}, headers=headers)
    assert accepted.status_code == 200, accepted.text
    with env.db.runtime.begin() as db:
        db.execute(text("SET LOCAL caredesk.outcomes = 'on'"))
        snapshot = db.scalar(text("SELECT local_discovery_doctor_reviews(:doctor, 'governance-021')"),
                             {"doctor": branch["doctor_id"]})
    assert snapshot["ratings_available"] is False and snapshot["items"] == []
    complaint = env.call("POST", f"/reviews/{case['review_id']}/reports", "doctor_1", data={"reason": "content"})
    assert complaint.status_code == 201, complaint.text
    listed = env.call("GET", branch["path"] + "/reviews", "doctor_1")
    assert listed.status_code == 200, listed.text
    [item] = listed.json()["items"]
    assert item["own_case"]["id"] == complaint.json()["id"]
    assert "Private synthetic data" not in listed.text
    assert env.call("GET", branch["path"] + "/reviews", "owner_b").status_code == 404

    report = branch["path"] + "/reports/attendance"
    aggregates = env.call("GET", report, "founder")
    assert aggregates.status_code == 200, aggregates.text
    assert aggregates.json()["suppressed"] and aggregates.json()["metrics"] is None
    assert env.call("GET", report + "?month=" + date.today().isoformat(), "founder").status_code == 422
