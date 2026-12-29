"""Combined 015 (queue updates) + 016 (sandbox payment reconciliation) integration tests."""

from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text

from clinic_platform.messaging.worker import QueueEventWorker
from main import create_app
from tests.reconcile_clinic_payments.conftest import create_hold, open_checkout, simulate
from tests.reserve_and_move_visits.conftest import _seed_patient, fetch_slots
from tests.run_clinic_shift.conftest import clinic_shift_env, directory_env, identity_postgres, migrate, set_session_mfa  # noqa: F401


def test_combined_linear_migration_roundtrip_014_013_012(identity_postgres):
    pg = identity_postgres
    repo_root = Path(__file__).resolve().parents[2]
    cfg = Config(str(repo_root / "alembic.ini"))
    cfg.set_main_option("script_location", str(repo_root / "migrations"))
    script = ScriptDirectory.from_config(cfg)
    assert len(script.get_heads()) == 1
    assert "014_reconcile_clinic_payments" in {rev.revision for rev in script.walk_revisions()}
    assert script.get_revision("014_reconcile_clinic_payments").down_revision == "013_deliver_queue_updates"
    assert script.get_revision("013_deliver_queue_updates").down_revision == "012_ground_clinic_reception"

    migrate(pg, "upgrade", "014_reconcile_clinic_payments")
    with pg.writer.begin() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == "014_reconcile_clinic_payments"
    migrate(pg, "downgrade", "013_deliver_queue_updates")
    with pg.writer.begin() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == "013_deliver_queue_updates"
        assert db.scalar(text("SELECT to_regclass('checkout_sessions')")) is None
        assert db.scalar(text("SELECT to_regclass('waiting_lists') IS NOT NULL"))
        assert db.scalar(text("SELECT to_regclass('inbox_events') IS NOT NULL"))
    migrate(pg, "downgrade", "012_ground_clinic_reception")
    with pg.writer.begin() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == "012_ground_clinic_reception"
        assert db.scalar(text("SELECT to_regclass('waiting_lists')")) is None
        assert db.scalar(text("SELECT to_regclass('inbox_events')")) is None
    migrate(pg, "upgrade", "014_reconcile_clinic_payments")


def test_combined_checkout_cancel_waitlist_worker_refund_and_settlement(monkeypatch, request):
    monkeypatch.setenv("PATIENT_PORTAL_ENABLED", "true")
    monkeypatch.setenv("PRIVACY_RIGHTS_ENABLED", "true")
    monkeypatch.setenv("QUEUE_UPDATES_ENABLED", "true")
    monkeypatch.setenv("SANDBOX_PAYMENTS_ENABLED", "true")
    monkeypatch.setenv("SANDBOX_PAYMENTS_SIGNING_SECRET", uuid4().hex)

    env, branches, day = request.getfixturevalue("clinic_shift_env")
    migrate(env.db, "upgrade", "014_reconcile_clinic_payments")
    branch = branches["a1_doc1"]
    branch_path = branch["path"]

    # 1. Patient P holds slot[0], completes sandbox deposit checkout and confirms booking.
    slot = fetch_slots(env, branch, day)[0]
    hold = create_hold(env, branch, day)
    checkout = open_checkout(env, branch, hold, key="combo-015-016-pay")
    assert simulate(env, checkout, "captured")["state"] == "pending"
    confirmed = env.call("POST", f"/me/payments/{checkout['id']}/confirm", "patient_p")
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["state"] == "confirmed"
    assert confirmed.json()["receipt_no"]

    # 2. Second patient joins the waiting list covering the same service & slot window.
    _seed_patient(env, "combo_waiter", "Synthetic Combo Waiter")
    starts = datetime.fromisoformat(slot["starts_at"])
    enrolled = env.call(
        "POST", branch_path + "/waitlist", "combo_waiter",
        data={
            "service_id": branch["service"],
            "earliest": (starts - timedelta(hours=1)).isoformat(),
            "latest": (starts + timedelta(hours=2)).isoformat(),
        },
        headers={"Idempotency-Key": "combo-wait-001"},
    )
    assert enrolled.status_code == 201, enrolled.text

    # 3. Staff cancels Patient P's visit -> Feature 015 outbox worker automatically offers released slot to combo_waiter.
    with env.db.writer.begin() as db:
        appt_ver = db.scalar(text("SELECT version FROM appointments WHERE id = :id"), {"id": hold["id"]})
    cancelled = env.call(
        "POST", f"{branch_path}/appointments/{hold['id']}/cancel", "receptionist_a",
        data={"expected_policy_version": hold["policy_version"], "reason_code": "patient_change"},
        headers={"If-Match": f'"{appt_ver}"'},
    )
    assert cancelled.status_code == 200, cancelled.text

    worker = QueueEventWorker(engine=env.db.runtime, worker_id=uuid4())
    processed = worker.process_batch(limit=20, request_id="req-combo-worker-1")
    matched = [r for r in processed if (r.get("outcome") or {}).get("match_outcome") == "offered"]
    assert len(matched) == 1

    wait_list = env.call("GET", branch_path + "/waitlist", "combo_waiter")
    assert wait_list.status_code == 200, wait_list.text
    [entry] = wait_list.json()["items"]
    assert entry["status"] == "offered"

    # 4. Staff requests partial electronic refund and independent manager with fresh MFA approves it.
    refund_req = env.call(
        "POST", branch_path + "/refunds", "receptionist_a",
        key="combo-refund-001",
        data={"checkout_id": checkout["id"], "amount_minor": 1000, "reason_code": "cancellation"},
    )
    assert refund_req.status_code == 201, refund_req.text
    refund = refund_req.json()
    set_session_mfa(env, "manager_a", fresh=True)
    approved = env.call(
        "POST", f"{branch_path}/refunds/{refund['id']}/approve", "manager_a",
        headers={"If-Match": f'"{refund["version"]}"'},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["state"] == "settled"

    settlement = env.call("GET", branch_path + "/settlements", "accountant_a")
    assert settlement.status_code == 200, settlement.text
    assert settlement.json()["captured_minor"] == checkout["amount_minor"]
    assert settlement.json()["refunded_minor"] == 1000
    assert settlement.json()["unexplained_minor"] == 0

    # 5. Scoped queue event stream works independently alongside active sandbox billing.
    events = env.call("GET", branch_path + "/queue/events", "receptionist_a")
    assert events.status_code == 200, events.text
    assert events.json()["mode"] == "snapshot" and events.json()["cursor"]

    # 6. Guarded downgrade refuses removal when either 016 or 015 evidence exists.
    with pytest.raises(RuntimeError, match="Preserve sandbox payment"):
        migrate(env.db, "downgrade", "013_deliver_queue_updates")


def test_independent_feature_switches_isolate_015_and_016(monkeypatch):
    monkeypatch.setenv("WORKPLACE_DIRECTORY_ENABLED", "false")
    monkeypatch.delenv("QUEUE_UPDATES_ENABLED", raising=False)
    monkeypatch.delenv("SANDBOX_PAYMENTS_ENABLED", raising=False)
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/me/notifications").status_code == 404
        assert client.get("/api/v1/me/payments").status_code == 404
