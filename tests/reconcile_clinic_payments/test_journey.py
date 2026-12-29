import json
import os
import time

from fastapi.testclient import TestClient
from sqlalchemy import text

from clinic_platform.billing.sandbox import SandboxAdapter

from tests.reconcile_clinic_payments.conftest import create_hold, open_checkout, simulate
from tests.reserve_and_move_visits.conftest import _seed_patient


def test_checkout_payment_and_booking_keep_separate_evidence(finance_env):
    env, branch, day = finance_env
    hold = create_hold(env, branch, day)
    checkout = open_checkout(env, branch, hold)
    assert checkout["state"] == "pending"
    assert checkout["remaining_minor"] + checkout["amount_minor"] == hold["amount_minor"]
    assert open_checkout(env, branch, hold)["id"] == checkout["id"]
    path = "/me/payments/" + checkout["id"]
    assert env.call("POST", path + "/confirm", "patient_p").json()["state"] == "pending"
    _seed_patient(env, "patient_other", "Synthetic Other")
    assert env.call("GET", path, "patient_other").status_code == 404
    assert simulate(env, checkout, "captured")["state"] == "pending"
    completed = env.call("POST", path + "/confirm", "patient_p")
    assert completed.status_code == 200, completed.text
    assert completed.json()["state"] == "confirmed"
    assert completed.json()["receipt_no"]
    assert completed.json()["visit_reference"] == hold["public_reference"]
    assert env.call("POST", path + "/confirm", "patient_p").json()["receipt_no"] == completed.json()["receipt_no"]
    with env.db.writer.begin() as db:
        assert db.scalar(text("SELECT count(*) FROM payments WHERE provider = 'sandbox'")) == 1


def test_failed_late_and_duplicate_events_never_reclaim_capacity(finance_env):
    env, branch, day = finance_env
    hold = create_hold(env, branch, day)
    checkout = open_checkout(env, branch, hold)
    assert simulate(env, checkout, "failed")["state"] == "failed"
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE appointments SET hold_expires_at=clock_timestamp()-interval '1 minute' WHERE id=:id"),
                   {"id": hold["id"]})
    for _ in range(51):
        assert simulate(env, checkout, "captured")["state"] == "review"
        assert simulate(env, checkout, "failed")["state"] == "review"
    path = "/me/payments/" + checkout["id"]
    assert env.call("POST", path + "/confirm", "patient_p").json()["state"] == "review"
    scoped = env.call("GET", branch["path"] + "/settlements", "accountant_a")
    assert scoped.status_code == 200, scoped.text
    assert scoped.json()["captured_minor"] == checkout["amount_minor"]
    assert scoped.json()["unexplained_minor"] == 0
    assert [item["id"] for item in scoped.json()["exceptions"]] == [checkout["id"]]
    with env.db.writer.begin() as db:
        assert db.scalar(text("SELECT count(*) FROM billing_inbox_events")) == 2
        assert db.scalar(text("SELECT count(*) FROM payments WHERE provider = 'sandbox' AND status = 'captured'")) == 0
        assert db.scalar(text("SELECT status FROM appointments WHERE id=:id"), {"id": hold["id"]}) != "confirmed"


def test_verified_callback_rejects_wrong_signature_and_changed_duplicate(finance_env):
    env, branch, day = finance_env
    checkout = open_checkout(env, branch, create_hold(env, branch, day))
    event = {
        "environment": "sandbox", "event_key": "event-016-test",
        "reference": checkout["provider_reference"], "outcome": "captured",
        "amount_minor": checkout["amount_minor"], "currency": "EGP",
    }
    sandbox = SandboxAdapter(os.environ["SANDBOX_PAYMENTS_SIGNING_SECRET"])
    timestamp = str(int(time.time()))
    path = "/api/v1/callbacks/payments/sandbox"
    with TestClient(env.app, base_url="https://app.caredesk.example") as client:
        body = json.dumps(event).encode()
        assert client.post(path, content=body, headers={
            "X-Sandbox-Time": timestamp, "X-Sandbox-Signature": "0" * 64,
        }).status_code == 401
        assert client.post(path, content=body, headers={
            "X-Sandbox-Time": timestamp, "X-Sandbox-Signature": sandbox.signature(body, timestamp),
        }).status_code == 200
        changed = json.dumps({**event, "amount_minor": event["amount_minor"] + 1}).encode()
        duplicate = client.post(path, content=changed, headers={
            "X-Sandbox-Time": timestamp, "X-Sandbox-Signature": sandbox.signature(changed, timestamp),
        })
        assert duplicate.status_code == 409, duplicate.text
        # Unallowlisted provider, stale timestamp, non-sandbox environment, and non-EGP currency are refused.
        assert client.post("/api/v1/callbacks/payments/stripe", content=body, headers={
            "X-Sandbox-Time": timestamp, "X-Sandbox-Signature": sandbox.signature(body, timestamp),
        }).status_code == 404
        stale_ts = str(int(time.time()) - 400)
        assert client.post(path, content=body, headers={
            "X-Sandbox-Time": stale_ts, "X-Sandbox-Signature": sandbox.signature(body, stale_ts),
        }).status_code == 401
        prod_body = json.dumps({**event, "event_key": "ev-prod", "environment": "production"}).encode()
        assert client.post(path, content=prod_body, headers={
            "X-Sandbox-Time": timestamp, "X-Sandbox-Signature": sandbox.signature(prod_body, timestamp),
        }).status_code == 401
        usd_body = json.dumps({**event, "event_key": "ev-usd", "currency": "USD"}).encode()
        assert client.post(path, content=usd_body, headers={
            "X-Sandbox-Time": timestamp, "X-Sandbox-Signature": sandbox.signature(usd_body, timestamp),
        }).status_code == 401
    with env.db.writer.begin() as db:
        assert db.scalar(text("SELECT count(*) FROM billing_inbox_events")) == 1
        assert db.scalar(text("SELECT count(*) FROM billing_audit WHERE result='deny' AND resource_id IS NULL")) == 5


def test_hundred_reordered_events_and_mismatch_pauses_checkout_and_masks_admin(finance_env):
    env, branch, day = finance_env
    hold_ok = create_hold(env, branch, day)
    checkout_ok = open_checkout(env, branch, hold_ok, key="sc002_ok")
    sandbox = SandboxAdapter(os.environ["SANDBOX_PAYMENTS_SIGNING_SECRET"])
    timestamp = str(int(time.time()))
    callback_path = "/api/v1/callbacks/payments/sandbox"
    with TestClient(env.app, base_url="https://app.caredesk.example") as client:
        # 100 duplicated and reordered payment events (failed before captured, repeated keys, new keys)
        for idx in range(100):
            outcome = "failed" if idx % 3 == 0 else "captured"
            event_key = f"sc002-ev-{idx % 20}-{outcome}"
            payload = json.dumps({
                "environment": "sandbox",
                "event_key": event_key,
                "reference": checkout_ok["provider_reference"],
                "outcome": outcome,
                "amount_minor": checkout_ok["amount_minor"],
                "currency": "EGP",
            }).encode()
            resp = client.post(callback_path, content=payload, headers={
                "X-Sandbox-Time": timestamp,
                "X-Sandbox-Signature": sandbox.signature(payload, timestamp),
            })
            assert resp.status_code == 200, resp.text
    confirmed = env.call("POST", "/me/payments/" + checkout_ok["id"] + "/confirm", "patient_p")
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["state"] == "confirmed"
    settlement = env.call("GET", branch["path"] + "/settlements", "accountant_a")
    assert settlement.status_code == 200, settlement.text
    assert settlement.json()["captured_minor"] == checkout_ok["amount_minor"]
    assert settlement.json()["credited_minor"] == checkout_ok["amount_minor"]
    assert settlement.json()["unexplained_minor"] == 0
    with env.db.writer.begin() as db:
        assert db.scalar(text("SELECT count(*) FROM payments WHERE provider = 'sandbox' AND status = 'captured'")) == 1

    # Now trigger an amount mismatch on a second checkout; branch checkouts must pause (503) and admin view stays masked.
    hold_bad = create_hold(env, branch, day)
    checkout_bad = open_checkout(env, branch, hold_bad, key="sc002_bad")
    bad_payload = json.dumps({
        "environment": "sandbox",
        "event_key": "sc002-mismatch-1",
        "reference": checkout_bad["provider_reference"],
        "outcome": "captured",
        "amount_minor": checkout_bad["amount_minor"] + 50,
        "currency": "EGP",
    }).encode()
    with TestClient(env.app, base_url="https://app.caredesk.example") as client:
        mismatch = client.post(callback_path, content=bad_payload, headers={
            "X-Sandbox-Time": timestamp,
            "X-Sandbox-Signature": sandbox.signature(bad_payload, timestamp),
        })
        assert mismatch.status_code == 409, mismatch.text
        assert mismatch.json()["error"]["code"] == "amount_mismatch"

    paused_hold = create_hold(env, branch, day)
    paused = env.call("POST", branch["path"] + "/checkout", "patient_p", key="sc002_paused", data={
        "hold_id": paused_hold["id"],
        "expected_amount_minor": (paused_hold["amount_minor"] + 1) // 2,
        "agreed_to_terms": True,
    }, headers={"If-Match": '"' + str(paused_hold["version"]) + '"'})
    assert paused.status_code == 503, paused.text

    after = env.call("GET", branch["path"] + "/settlements", "accountant_a")
    assert after.status_code == 200
    assert after.json()["unexplained_minor"] == checkout_bad["amount_minor"] + 50

    assert env.call("GET", "/admin/payments", "accountant_a").status_code == 403
    admin_view = env.call("GET", "/admin/payments", "super_admin")
    assert admin_view.status_code == 200, admin_view.text
    assert admin_view.json()["masked"] is True
    assert admin_view.json()["exceptions"] == [{"reason": "amount_mismatch", "count": 1}]


def test_daily_settlement_separates_cash_expenses_and_electronic(finance_env):
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo
    from tests.run_clinic_shift.conftest import book_provisional_visit, fetch_slots

    env, branch, day = finance_env
    today_cairo = datetime.now(timezone.utc).astimezone(ZoneInfo("Africa/Cairo")).date().isoformat()
    # 1. Electronic sandbox deposit (10,000 minor)
    hold = create_hold(env, branch, day)
    checkout = open_checkout(env, branch, hold, key="sep_electronic")
    simulate(env, checkout, "captured")
    assert env.call("POST", "/me/payments/" + checkout["id"] + "/confirm", "patient_p").status_code == 200

    # 2. Cash collection (7,000 minor) + posted cash expense (1,500 minor) via Feature 012
    slot = fetch_slots(env, branch, day)[0]
    _, appt = book_provisional_visit(env, branch, "receptionist_a", slot, name="Cash Patient", phone="+201099887766")
    inv = env.call("POST", branch["path"] + "/invoices", "receptionist_a", key="sep_inv", data={
        "appointment_id": appt["id"],
    })
    assert inv.status_code == 201, inv.text
    cash_pay = env.call("POST", branch["path"] + "/cash", "receptionist_a", key="sep_cash", data={
        "invoice_id": inv.json()["invoice"]["id"],
        "amount_minor": 7000,
        "currency": "EGP",
        "collector_reference": "CASH-SEP-016",
    })
    assert cash_pay.status_code == 201, cash_pay.text
    exp = env.call("POST", branch["path"] + "/expenses", "manager_a", key="sep_exp", data={
        "local_day": today_cairo,
        "amount_minor": 1500,
        "currency": "EGP",
        "category": "supplies",
        "reason": "Synthetic clinic supplies",
    })
    assert exp.status_code == 201, exp.text

    # Feature 012 cash close journal sees ONLY cash (7,000 - 1,500 = 5,500), never the 10,000 electronic capture!
    close_view = env.call("GET", branch["path"] + f"/close?day={today_cairo}&currency=EGP", "accountant_a")
    assert close_view.status_code == 200, close_view.text
    assert close_view.json()["captured_cash_minor"] == 7000
    assert close_view.json()["cash_expenses_minor"] == 1500
    assert close_view.json()["expected_minor"] == 5500

    # Feature 016 settlement separates electronic captures/credits from cash receipts & cash expenses with 0 variance.
    settlement = env.call("GET", branch["path"] + f"/settlements?day={today_cairo}", "accountant_a")
    assert settlement.status_code == 200, settlement.text
    data = settlement.json()
    assert data["captured_minor"] == checkout["amount_minor"]
    assert data["credited_minor"] == checkout["amount_minor"]
    assert data["provider_minor"] == checkout["amount_minor"]
    assert data["cash_minor"] == 7000
    assert data["cash_expenses_minor"] == 1500
    assert data["unexplained_minor"] == 0
