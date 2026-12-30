from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import time
from uuid import uuid4

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text

from main import create_app
from tests.run_clinic_shift.conftest import set_session_mfa
from tests.verify_clinic_directory.conftest import directory_env, identity_postgres, migrate
from tests.verify_clinic_directory.test_offerings_preview import _setup_approved_clinic


REVISION = "020_connect_approved_channel"
CALLBACK = "/api/v1/callbacks/approved-channel/calendar"


def test_secure_migration_round_trip(identity_postgres):
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[2] / "migrations"))
    script = ScriptDirectory.from_config(config)
    assert len(script.get_heads()) == 1
    parent = script.get_revision(REVISION).down_revision
    migrate(identity_postgres, "upgrade", REVISION)
    with identity_postgres.runtime.connect() as db:
        rows = db.execute(text("SELECT relrowsecurity, relforcerowsecurity, has_table_privilege(oid, 'SELECT') "
                               "FROM pg_class WHERE oid IN (to_regclass('approved_channel_links'), "
                               "to_regclass('approved_channel_receipts'), to_regclass('approved_channel_audit'))")).all()
        assert rows == [(True, True, False)] * 3
    migrate(identity_postgres, "downgrade", parent)
    migrate(identity_postgres, "upgrade", REVISION)
    with identity_postgres.runtime.begin() as db:
        db.execute(text("SELECT approved_channel_deny('unauthorized', 'test-022')"))
    with pytest.raises(RuntimeError, match="Preserve Feature 022"):
        migrate(identity_postgres, "downgrade", parent)


def test_default_off(monkeypatch):
    monkeypatch.setenv("ACCOUNT_LIFECYCLE_ENABLED", "true")
    monkeypatch.setenv("PLATFORM_ADMIN_ENABLED", "true")
    monkeypatch.delenv("APPROVED_CHANNEL_ENABLED", raising=False)
    with TestClient(create_app()) as client:
        assert client.post(CALLBACK, json={}).status_code == 404
        assert client.get("/api/v1/admin/integrations").status_code == 404


def test_independent_approval_replay_and_disconnect(monkeypatch, request):
    monkeypatch.setenv("PLATFORM_ADMIN_ENABLED", "true")
    monkeypatch.setenv("APPROVED_CHANNEL_ENABLED", "true")
    monkeypatch.setenv("APPROVED_CHANNEL_SIGNING_SECRET", uuid4().hex)
    env = request.getfixturevalue("directory_env")
    migrate(env.db, "upgrade", "head")
    clinic, branch = _setup_approved_clinic(env, "founder", "channel-a", "عيادة", "Channel A", "main")
    other, _ = _setup_approved_clinic(env, "owner_b", "channel-b", "عيادة", "Channel B", "main")
    set_session_mfa(env, "founder", fresh=True)
    route = f"/clinics/{clinic}/integrations"
    data = {"branch_id": branch, "consent_revision": 1, "approved_fields_only": True}
    initial = env.call("POST", route, "founder", data=data, key="channel-022")
    assert initial.status_code == 201, initial.text
    link = initial.json()
    assert link["status"] == "pending" and link["fields"] == ["starts_at", "ends_at", "busy"]
    assert env.call("POST", route, "founder", data=data, key="channel-022").json() == link
    assert env.call("POST", route, "founder", data=data, key="channel-another").status_code == 409
    assert env.call("GET", route, "owner_b").status_code == 404
    assert env.call("GET", f"/clinics/{other}/integrations", "owner_b").json() == {"items": []}

    calendar = env.app.state.approved_channel.calendar
    starts = datetime.now(timezone.utc) + timedelta(hours=1)
    payload = {
        "source": "sandbox_calendar", "schema_revision": 1, "link_id": link["id"], "link_revision": 2,
        "event_key": str(uuid4()), "busy": True, "starts_at": starts.isoformat(),
        "ends_at": (starts + timedelta(minutes=30)).isoformat(),
    }

    with TestClient(env.app) as client:
        def publish(event, *, signature_valid=True):
            raw = json.dumps(event).encode()
            timestamp = str(int(time.time()))
            signature = calendar.sign(raw, timestamp) if signature_valid else "0" * 64
            return client.post(CALLBACK, content=raw,
                               headers={"X-Calendar-Signature": signature, "X-Calendar-Time": timestamp})

        assert publish(payload, signature_valid=False).status_code == 401
        assert publish(payload).status_code == 404
        review = f"/admin/integrations/{link['id']}/decision"
        approval = {"decision": "approve", "checks": {key: True for key in ("demand", "privacy", "cost", "fallback", "safety")}}
        assert env.call("POST", review, "founder", data=approval, headers={"If-Match": '"1"'}).status_code == 403
        assert env.call("POST", review, "super_admin", data={"decision": "approve"}, headers={"If-Match": '"1"'}).status_code == 422
        active = env.call("POST", review, "super_admin", data=approval, headers={"If-Match": '"1"'})
        assert active.status_code == 200 and active.json()["status"] == "active", active.text
        receipt_id = None
        for index in range(100):
            response = publish(payload)
            assert response.status_code == 200, response.text
            receipt_id = receipt_id or response.json()["receipt_id"]
            assert response.json() == {"receipt_id": receipt_id, "status": "reviewable_busy_interval", "replayed": bool(index)}

        modified = publish({**payload, "ends_at": (starts + timedelta(minutes=60)).isoformat()})
        assert modified.status_code == 409 and modified.json()["status"] == "review_required"
        private_field = publish({**payload, "patient_name": "Private synthetic data"})
        assert private_field.status_code == 422

        disconnected = env.call("DELETE", route + "/" + link["id"], "founder", headers={"If-Match": '"2"'})
        assert disconnected.status_code == 200 and disconnected.json()["status"] == "disconnected", disconnected.text
        assert publish(payload).status_code == 404
        assert env.call("GET", f"/clinics/{other}/integrations", "owner_b").status_code == 200

        with ThreadPoolExecutor(max_workers=2) as workers:
            for _ in range(20):
                opened = env.call("POST", route, "founder", data=data)
                assert opened.status_code == 201, opened.text
                next_id = opened.json()["id"]
                granted = env.call("POST", f"/admin/integrations/{next_id}/decision", "super_admin", data=approval,
                                   headers={"If-Match": '"1"'})
                assert granted.status_code == 200, granted.text
                event = {**payload, "link_id": next_id, "event_key": str(uuid4())}
                receipt = workers.submit(publish, event)
                withdrawal = workers.submit(env.call, "DELETE", route + "/" + next_id, "founder",
                                            headers={"If-Match": '"2"'})
                assert withdrawal.result().status_code == 200
                assert receipt.result().status_code in (200, 404)
                assert publish(event).status_code == 404
    with env.db.writer.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM approved_channel_receipts")) >= 1
        assert db.scalar(text("SELECT count(*) FROM approved_channel_receipts WHERE discarded_at IS NULL "
                              "OR starts_at IS NOT NULL OR ends_at IS NOT NULL")) == 0
        assert db.scalar(text("SELECT count(*) FROM appointments")) == 0
