from math import ceil
from time import perf_counter
from urllib.parse import urlencode

from fastapi.testclient import TestClient

from clinic_platform.identity.sessions import SESSION_COOKIE
from tests.reserve_and_move_visits.conftest import (
    booking_env, directory_env, identity_postgres, fetch_slots, terms_from_slot,
)
from tests.secure_account_lifecycle.conftest import TRUSTED_ORIGIN


def percentile95(samples):
    return sorted(samples)[ceil(0.95 * len(samples)) - 1]


def test_t10_t14_local_outage_canary_and_response_budgets(booking_env, record_property):
    env, (alpha, beta), first_day, _ = booking_env
    env.app.state.graph = None
    slot_query = alpha["path"] + "/slots?" + urlencode({
        "service_id": alpha["service"],
        "start_date": first_day.isoformat(),
        "end_date": first_day.isoformat(),
    })
    samples = {name: [] for name in ("search", "slot", "write", "read")}

    def measure(kind, next_call):
        start = perf_counter()
        response = next_call()
        samples[kind].append((perf_counter() - start) * 1000)
        return response

    # Reuse persistent HTTP clients (one anonymous, one authenticated patient) so measurements reflect
    # actual API + PostgreSQL 16 response latency rather than per-call TestClient/AnyIO portal teardown.
    anon = TestClient(env.app, base_url=TRUSTED_ORIGIN)
    patient_a_client = TestClient(env.app, base_url=TRUSTED_ORIGIN)
    patient_a = env.actors["patient_a"]
    patient_a_client.cookies.set(SESSION_COOKIE, patient_a.token, domain="app.caredesk.example")
    try:
        assert anon.get("/api/v1/directory/doctors", headers={"Accept-Language": "en-EG"}).status_code == 200
        assert anon.get("/api/v1" + slot_query, headers={"Accept-Language": "en-EG"}).status_code == 200

        for iteration in range(20):
            locale = "ar-EG" if iteration % 2 else "en-EG"
            found = measure("search", lambda: anon.get("/api/v1/directory/doctors", headers={"Accept-Language": locale}))
            assert found.status_code == 200, found.text
            available = measure("slot", lambda: anon.get("/api/v1" + slot_query, headers={"Accept-Language": locale}))
            assert available.status_code == 200, available.text
            slot = available.json()["items"][0]
            placement = measure("write", lambda: patient_a_client.post(
                "/api/v1" + alpha["path"] + "/appointments",
                json=terms_from_slot(alpha, slot),
                headers={
                    "Accept-Language": locale,
                    "Origin": TRUSTED_ORIGIN,
                    "X-CSRF-Token": patient_a.csrf,
                    "Idempotency-Key": f"release-book-{iteration}",
                },
            ))
            assert placement.status_code == 201, placement.text
            receipt = placement.json()["receipt"]
            lookup = f"/visits/{receipt['id']}"
            own = measure("read", lambda: patient_a_client.get("/api/v1" + lookup, headers={"Accept-Language": locale}))
            assert own.status_code == 200 and own.json()["status"] == "confirmed"
            assert anon.get("/api/v1" + lookup).status_code == 401
            denied = env.call("GET", lookup, "patient_b")
            missing = env.call("GET", "/visits/00000000-0000-0000-0000-000000000001", "patient_b")
            assert denied.status_code == missing.status_code == 404
            assert denied.json()["error"]["code"] == missing.json()["error"]["code"]
            assert receipt["public_reference"] not in denied.text
            cancel_payload = {"expected_policy_version": receipt["policy_version"], "reason_code": "patient_change"}
            revision = {"If-Match": f'"{receipt["version"]}"'}
            wrong_tenant = env.call("POST", beta["path"] + f"/appointments/{receipt['id']}/cancel", "owner_b",
                                    data=cancel_payload, headers=revision)
            assert wrong_tenant.status_code in (403, 404), wrong_tenant.text
            result = measure("write", lambda: patient_a_client.post(
                "/api/v1" + alpha["path"] + f"/appointments/{receipt['id']}/cancel",
                json=cancel_payload,
                headers={
                    "Accept-Language": locale,
                    "Origin": TRUSTED_ORIGIN,
                    "X-CSRF-Token": patient_a.csrf,
                    "Idempotency-Key": f"release-cancel-{iteration}",
                    **revision,
                },
            ))
            assert result.status_code == 200, result.text
    finally:
        anon.close()
        patient_a_client.close()

    for kind, budget in {"search": 500, "slot": 350, "read": 300, "write": 750}.items():
        p95 = percentile95(samples[kind])
        record_property(f"{kind}_sample_count", len(samples[kind]))
        record_property(f"{kind}_p95_ms", round(p95, 2))
        assert p95 <= budget, f"{kind} local synthetic p95 {p95:.2f} ms exceeded {budget} ms"
