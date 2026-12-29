from math import ceil
from time import perf_counter

from sqlalchemy import text

from tests.tenancy.test_roster import roster
from tests.tenancy.test_workplaces import bearer


def test_one_hundred_authorised_reads_and_audit_reconciliation(directory, directory_client):
    path = roster(directory.clinic_a, directory.a_east)
    headers = bearer(directory.receptionist_token)
    ids = [f"measured-{i:03d}" for i in range(100)]
    elapsed_ms = []
    for request_id in ids:
        start = perf_counter()
        response = directory_client.get(path, headers={**headers, "X-Request-ID": request_id})
        elapsed_ms.append((perf_counter() - start) * 1000)
        assert response.status_code == 200
    inaccessible = roster(directory.clinic_a, directory.a_west)
    for i in range(3):
        assert directory_client.get(inaccessible, headers={
            **headers, "X-Request-ID": f"measured-denial-{i}",
        }).status_code == 404
    within_budget = sum(duration <= 300 for duration in elapsed_ms)
    print(f"Authorised reads ≤300 ms: {within_budget}/100; p95: {sorted(elapsed_ms)[ceil(0.95 * len(elapsed_ms)) - 1]:.1f} ms")
    assert within_budget >= 95
    with directory.postgres.migration.connect() as db:
        records = db.execute(text(
            "SELECT request_id, result FROM audit_logs WHERE left(request_id, 9) = 'measured-'"
        )).all()
    assert sorted(records) == sorted([(i, "allow") for i in ids] +
                                     [(f"measured-denial-{i}", "deny") for i in range(3)])
