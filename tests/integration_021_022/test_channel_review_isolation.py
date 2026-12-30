from datetime import datetime, timedelta
import json
import time
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from tests.reconcile_clinic_payments.conftest import create_hold, open_checkout, simulate
from tests.run_clinic_shift.conftest import clinic_shift_env, directory_env, identity_postgres, migrate, set_session_mfa


def test_calendar_receipt_and_disconnect_preserve_booking_payment_and_review(monkeypatch, request):
    for flag in ("PLATFORM_ADMIN", "OUTCOMES", "PATIENT_PORTAL", "APPROVED_CHANNEL", "SANDBOX_PAYMENTS"):
        monkeypatch.setenv(f"{flag}_ENABLED", "true")
    monkeypatch.setenv("APPROVED_CHANNEL_SIGNING_SECRET", uuid4().hex)
    monkeypatch.setenv("SANDBOX_PAYMENTS_SIGNING_SECRET", uuid4().hex)
    env, branches, day = request.getfixturevalue("clinic_shift_env")
    migrate(env.db, "upgrade", "head")

    branch = branches["a1_doc1"]
    hold = create_hold(env, branch, day)
    payment = open_checkout(env, branch, hold)
    simulate(env, payment, "captured")
    pay_path = f"/me/payments/{payment['id']}"
    confirmed = env.call("POST", pay_path + "/confirm", "patient_p")
    assert confirmed.status_code == 200 and confirmed.json()["state"] == "confirmed", confirmed.text

    set_session_mfa(env, "founder", fresh=True)
    route = f"/clinics/{branch['clinic']}/integrations"
    pending = env.call("POST", route, "founder", data={
        "branch_id": branch["branch"], "consent_revision": 1, "approved_fields_only": True,
    })
    assert pending.status_code == 201, pending.text
    link_id = pending.json()["id"]
    decision = env.call("POST", f"/admin/integrations/{link_id}/decision", "super_admin", headers={"If-Match": '"1"'}, data={
        "decision": "approve", "checks": {key: True for key in ("demand", "privacy", "cost", "fallback", "safety")},
    })
    assert decision.status_code == 200 and decision.json()["status"] == "active", decision.text

    starts = datetime.fromisoformat(hold["starts_at"])
    body = json.dumps({"source": "sandbox_calendar", "schema_revision": 1, "link_id": link_id, "link_revision": 2,
        "event_key": str(uuid4()), "busy": True, "starts_at": starts.isoformat(),
        "ends_at": (starts + timedelta(minutes=30)).isoformat()}).encode()
    calendar = env.app.state.approved_channel.calendar
    stamp = str(int(time.time()))
    signature = calendar.sign(body, stamp)
    headers = {"X-Calendar-Signature": signature, "X-Calendar-Time": stamp}

    callback = "/api/v1/callbacks/approved-channel/calendar"
    client = TestClient(env.app)
    try:
        assert client.post("/api/v1/callbacks/payments/sandbox", content=body, headers=headers).status_code == 401
        received = client.post(callback, content=body, headers=headers)
        assert received.status_code == 200 and received.json()["status"] == "reviewable_busy_interval", received.text
        [preview] = env.call("GET", route, "founder").json()["items"]
        assert len(preview["preview"]) == 1 and preview["preview"][0]["busy"] is True
        visit = env.call("GET", f"/visits/{hold['id']}", "patient_p")
        assert visit.status_code == 200 and visit.json()["status"] == "confirmed"
        disconnected = env.call("DELETE", route + "/" + link_id, "founder", headers={"If-Match": '"2"'})
        assert disconnected.status_code == 200, disconnected.text
        assert disconnected.json()["preview"] == []
        assert client.post(callback, content=body, headers=headers).status_code == 404
    finally:
        client.close()

    # Seed the authoritative completion to isolate review eligibility from shift workflow mechanics.
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE appointments SET status = 'completed' WHERE id = :id"), {"id": hold["id"]})
        assert db.scalar(text("SELECT count(*) FROM approved_channel_receipts WHERE discarded_at IS NOT NULL")) == 1
    review = env.call("POST", branch["path"] + f"/appointments/{hold['id']}/review", "patient_p", data={"stars": 5})
    assert review.status_code == 201 and review.json()["status"] == "pending", review.text
    assert env.call("GET", pay_path, "patient_p").json()["state"] == "confirmed"
