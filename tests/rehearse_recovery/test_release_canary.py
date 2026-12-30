from math import ceil
from time import perf_counter
from urllib.parse import urlencode

from tests.reserve_and_move_visits.conftest import (
    booking_env, directory_env, identity_postgres, fetch_slots, terms_from_slot,
)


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

    # One warmup call per read surface avoids counting one-time pool/plan initialization as p95 latency.
    assert env.call("GET", "/directory/doctors", locale="en-EG").status_code == 200
    assert env.call("GET", slot_query, locale="en-EG").status_code == 200

    # 20 bilingual iterations ensure ceil(0.95 * n) - 1 is a true p95 rather than p100 max.
    for iteration in range(20):
        locale = "ar-EG" if iteration % 2 else "en-EG"
        found = measure("search", lambda: env.call("GET", "/directory/doctors", locale=locale))
        assert found.status_code == 200, found.text
        available = measure("slot", lambda: env.call("GET", slot_query, locale=locale))
        assert available.status_code == 200, available.text
        slot = available.json()["items"][0]
        placement = measure("write", lambda: env.call(
            "POST", alpha["path"] + "/appointments", "patient_a",
            data=terms_from_slot(alpha, slot), locale=locale, key=f"release-book-{iteration}",
        ))
        assert placement.status_code == 201, placement.text
        receipt = placement.json()["receipt"]
        lookup = f"/visits/{receipt['id']}"
        own = measure("read", lambda: env.call("GET", lookup, "patient_a", locale=locale))
        assert own.status_code == 200 and own.json()["status"] == "confirmed"
        assert env.call("GET", lookup).status_code == 401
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
        result = measure("write", lambda: env.call(
            "POST", alpha["path"] + f"/appointments/{receipt['id']}/cancel", "patient_a",
            data=cancel_payload, headers=revision, key=f"release-cancel-{iteration}",
        ))
        assert result.status_code == 200, result.text

    for kind, budget in {"search": 500, "slot": 350, "read": 300, "write": 750}.items():
        p95 = percentile95(samples[kind])
        record_property(f"{kind}_sample_count", len(samples[kind]))
        record_property(f"{kind}_p95_ms", round(p95, 2))
        assert p95 <= budget, f"{kind} local synthetic p95 {p95:.2f} ms exceeded {budget} ms"
