"""Performance & AI-offline independence tests for Feature 009 (SC-002 p95 <= 750ms, p99 <= 1500ms, T10)."""

from math import ceil
from time import perf_counter

from tests.reserve_and_move_visits.conftest import confirm_terms_from_slot, fetch_slots, terms_from_slot


def test_booking_commands_meet_p95_p99_targets_with_ai_provider_offline(booking_env):
    env, (alpha, _), day1, _ = booking_env
    # T10: ensure AI graph is completely unavailable while booking authority operates normally.
    env.app.state.graph = None
    slots = fetch_slots(env, alpha, day1)
    assert len(slots) >= 4
    slot_a, slot_b = slots[0], slots[1]

    samples_ms: list[float] = []
    # 20 cycles of (book + atomic move + cancel) = 60 real PostgreSQL 16 write commands.
    for cycle in range(20):
        t0 = perf_counter()
        booked = env.call("POST", alpha["path"] + "/appointments", "patient_a",
                          data=terms_from_slot(alpha, slot_a, source="online"),
                          key=f"perf-book-{cycle}")
        samples_ms.append((perf_counter() - t0) * 1000)
        assert booked.status_code == 201, booked.text
        appt_id = booked.json()["receipt"]["id"]

        t1 = perf_counter()
        moved = env.call(
            "POST", f"{alpha['path']}/appointments/{appt_id}/reschedule", "patient_a",
            data={**confirm_terms_from_slot(alpha, slot_b), "target_slot_id": slot_b["id"], "reason_code": "visit_rescheduled"},
            headers={"If-Match": '"1"'},
            key=f"perf-move-{cycle}",
        )
        samples_ms.append((perf_counter() - t1) * 1000)
        assert moved.status_code == 200, moved.text
        succ_id = moved.json()["receipt"]["id"]

        t2 = perf_counter()
        cancelled = env.call(
            "POST", f"{alpha['path']}/appointments/{succ_id}/cancel", "patient_a",
            data={"reason_code": "patient_change", "expected_policy_version": slot_b["policy_version"]},
            headers={"If-Match": '"1"'},
            key=f"perf-cancel-{cycle}",
        )
        samples_ms.append((perf_counter() - t2) * 1000)
        assert cancelled.status_code == 200, cancelled.text

    ordered = sorted(samples_ms)
    p95 = ordered[ceil(0.95 * len(ordered)) - 1]
    p99 = ordered[ceil(0.99 * len(ordered)) - 1]
    print(f"Booking authority local API: n={len(ordered)} commands, p95={p95:.2f} ms, p99={p99:.2f} ms")
    assert p95 <= 750
    assert p99 <= 1500
