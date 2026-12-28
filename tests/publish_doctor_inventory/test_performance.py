from datetime import timedelta
from math import ceil
from time import perf_counter

from .test_publication import hours, slots


def test_slot_views_under_local_acceptance_target(schedule_env):
    env, branches, day = schedule_env
    for branch, start, end in zip(branches, ("09:00", "12:00"), ("12:00", "15:00")):
        rules = [hours(branch, day + timedelta(days=i), start, end)["rules"][0] for i in range(7)]
        response = env.call("PUT", branch["path"] + "/hours", branch["owner"],
                            data={**hours(branch, day), "rules": rules}, headers={"If-Match": '"1"'})
        assert response.status_code == 200, response.text
    samples = []
    for offset in range(60):
        for branch in branches:
            beginning = perf_counter()
            response = env.call("GET", slots(branch, day + timedelta(days=offset)))
            samples.append((perf_counter() - beginning) * 1000)
            assert response.status_code == 200, response.text
            if 7 <= offset < 59:
                assert len(response.json()["items"]) == 6
            if offset == 59:
                assert response.json()["items"] == []
    p95 = sorted(samples)[ceil(0.95 * len(samples)) - 1]
    print(f"Inventory local API p95: {p95:.2f} ms ({len(samples)} slot views)")
    assert p95 <= 350
