from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text

from tests.run_clinic_shift.conftest import set_session_mfa
from tests.verify_clinic_directory.conftest import directory_env, identity_postgres, migrate
from tests.verify_clinic_directory.test_offerings_preview import _setup_approved_clinic


@pytest.fixture
def subscriber(monkeypatch, request):
    for option in ("DOCTOR_INVENTORY", "BOOKING_AUTHORITY", "CLINIC_SHIFT", "SANDBOX_PAYMENTS", "SUBSCRIPTIONS"):
        monkeypatch.setenv(f"{option}_ENABLED", "true")
    monkeypatch.setenv("SANDBOX_PAYMENTS_SIGNING_SECRET", uuid4().hex)
    env = request.getfixturevalue("directory_env")
    migrate(env.db, "upgrade", "head")
    clinic, _ = _setup_approved_clinic(env, "founder", "metering-test", "عيادة", "Subscription clinic", "main")
    _setup_approved_clinic(env, "owner_b", "metering-other", "عيادة", "Other clinic", "main")
    set_session_mfa(env, "founder", fresh=True)
    return env, clinic, f"/clinics/{clinic}/subscription"


def test_default_off(monkeypatch):
    from main import create_app

    monkeypatch.delenv("SUBSCRIPTIONS_ENABLED", raising=False)
    for option in ("ACCOUNT_LIFECYCLE", "CLINIC_DIRECTORY", "DOCTOR_INVENTORY",
                   "BOOKING_AUTHORITY", "CLINIC_SHIFT", "SANDBOX_PAYMENTS"):
        monkeypatch.setenv(f"{option}_ENABLED", "true")
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/plans").status_code == 404
        assert client.post("/api/v1/callbacks/subscriptions/sandbox", json={}).status_code == 404
        assert client.get(f"/api/v1/clinics/{uuid4()}/subscription").status_code == 404


def test_scoped_trial_quote_and_replay(subscriber):
    env, clinic, route = subscriber
    assert env.call("GET", route).status_code == 401
    assert env.call("GET", route, "owner_b").status_code == 404
    assert env.call("GET", f"/clinics/{clinic}/usage", "founder").json()["metrics"]["branches"]["used"] == 1

    preview = env.call("POST", route + "/preview", "founder", data={"plan_code": "basic", "trial": True})
    assert preview.status_code == 200, preview.text
    quote = preview.json()
    assert quote["amount_minor"] == 0
    assert quote["next_charge_minor"] is None
    assert quote["limits"]["branches"] == 2
    body = {"quote_id": quote["id"], "agreed_to_terms": True}
    headers = {"If-Match": f'"{quote["version"]}"'}
    set_session_mfa(env, "founder", fresh=False)
    denied = env.call("POST", route + "/change", "founder", data=body, headers=headers)
    assert denied.status_code == 403, denied.text
    set_session_mfa(env, "founder", fresh=True)
    first = env.call("POST", route + "/change", "founder", data=body, headers=headers, key="trial_019")
    assert first.status_code == 200, first.text
    repeat = env.call("POST", route + "/change", "founder", data=body, headers=headers, key="trial_019")
    assert repeat.json() == first.json()
    assert env.call("GET", route, "founder").json()["state"] == "trial"
    assert env.call("GET", route + "/export", "founder").json()["invoices"] == []


def test_sandbox_capture_replay_and_renewal_failure(subscriber):
    env, clinic, route = subscriber

    def checkout(plan):
        preview = env.call("POST", route + "/preview", "founder",
                           data={"plan_code": plan, "renewal_opt_in": True})
        assert preview.status_code == 200, preview.text
        quote = preview.json()
        response = env.call("POST", route + "/checkout", "founder",
                            data={"quote_id": quote["id"], "agreed_to_terms": True},
                            headers={"If-Match": f'"{quote["version"]}"'})
        assert response.status_code == 200, response.text
        return response.json()["invoice_id"]

    invoice = checkout("basic")
    simulate = route + f"/invoices/{invoice}/simulate"
    assert env.call("POST", simulate, "owner_b", data={"outcome": "captured"}).status_code == 404
    result = env.call("POST", simulate, "founder", data={"outcome": "captured"})
    assert result.status_code == 200, result.text
    assert result.json() == {"invoice_id": invoice, "status": "paid", "replayed": False}
    with env.db.writer.begin() as db:
        assert db.scalar(text("SELECT count(*) FROM subscriptions")) == 1
        db.execute(text("UPDATE subscriptions SET period_start = now() - interval '31 days', "
                        "period_end = now() - interval '1 day' WHERE clinic_id = :clinic"), {"clinic": clinic})
    renewal = checkout("basic")
    failed = env.call("POST", route + f"/invoices/{renewal}/simulate", "founder", data={"outcome": "failed"})
    assert failed.status_code == 200, failed.text
    assert failed.json()["status"] == "failed"
    assert env.call("GET", route, "founder").json()["state"] == "grace"
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE subscriptions SET grace_until = now() - interval '1 second' WHERE clinic_id = :clinic"),
                   {"clinic": clinic})
    result = env.call("GET", f"/clinics/{clinic}/usage", "founder").json()
    assert result["state"] == "restricted"
    assert all(metric["remaining"] == 0 for metric in result["metrics"].values())
    for attempt in range(100):
        result = env.call("POST", route + f"/invoices/{renewal}/simulate", "founder", data={"outcome": "captured"})
        assert result.status_code == 200, result.text
        assert result.json() == {"invoice_id": renewal, "status": "paid", "replayed": bool(attempt)}
    with env.db.writer.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM subscriptions")) == 2
        assert db.scalar(text("SELECT count(*) FROM subscriptions WHERE closed_at IS NULL")) == 1
        assert db.scalar(text("SELECT count(*) FROM subscription_invoices WHERE status = 'paid'")) == 2


def test_last_branch_cannot_be_allocated_twice(subscriber):
    env, clinic, route = subscriber
    quote = env.call("POST", route + "/preview", "founder", data={"plan_code": "basic", "trial": True}).json()
    changed = env.call("POST", route + "/change", "founder", headers={"If-Match": f'"{quote["version"]}"'},
                       data={"quote_id": quote["id"], "agreed_to_terms": True})
    assert changed.status_code == 200, changed.text
    ready = Barrier(2, timeout=10)

    def create_branch(number):
        ready.wait()
        return env.call("POST", f"/clinics/{clinic}/branches", "founder", data={
            "code": f"extra-{number}", "name_ar": "فرع", "name_en": f"Extra {number}", "area_code": "cairo-nasr",
            "public_phone": "+20227350000", "tz": "Africa/Cairo", "address": {"street_en": "Main Street"},
        })

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = sorted(workers.map(create_branch, (1, 2)), key=lambda response: response.status_code)
    assert [result.status_code for result in results] == [201, 429], [result.text for result in results]
    assert results[1].json()["error"]["code"] == "subscription_limit"
    metric = env.call("GET", f"/clinics/{clinic}/usage", "founder").json()["metrics"]["branches"]
    assert (metric["used"], metric["remaining"]) == (2, 0)


def test_sandbox_worker_renews_opted_in_term_once(subscriber):
    env, clinic, route = subscriber
    quote = env.call("POST", route + "/preview", "founder",
                     data={"plan_code": "basic", "renewal_opt_in": True}).json()
    checkout = env.call("POST", route + "/checkout", "founder", headers={"If-Match": f'"{quote["version"]}"'},
                        data={"quote_id": quote["id"], "agreed_to_terms": True})
    assert checkout.status_code == 200, checkout.text
    capture = env.call("POST", route + f"/invoices/{checkout.json()['invoice_id']}/simulate", "founder",
                       data={"outcome": "captured"})
    assert capture.status_code == 200 and capture.json()["status"] == "paid", capture.text
    worker = env.app.state.subscriptions
    assert worker.run_sandbox_renewals(outcome="captured", limit=1, request_id="renewal-early") == []
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE subscriptions SET period_start = now() - interval '31 days', "
                        "period_end = now() - interval '1 day' WHERE clinic_id = :clinic"), {"clinic": clinic})
    ready = Barrier(2, timeout=10)

    def run(index):
        ready.wait()
        return worker.run_sandbox_renewals(outcome="captured", limit=1, request_id=f"renewal-race-{index}")

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = [result for batch in workers.map(run, (1, 2)) for result in batch]
    assert len({item["invoice_id"] for item in results}) == 1
    assert all(item["status"] == "paid" for item in results)
    with env.db.writer.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM subscription_invoices WHERE automatic_renewal_for IS NOT NULL")) == 1
        assert db.scalar(text("SELECT count(*) FROM subscriptions WHERE closed_at IS NULL")) == 1
