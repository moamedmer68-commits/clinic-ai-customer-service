from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import text

from tests.tenancy.test_roster import roster
from tests.tenancy.test_workplaces import bearer


def test_one_pool_connection_alternates_100_parallel_requests(directory, directory_client):
    targets = [
        (directory.receptionist_token, directory.clinic_a, directory.a_east, 200, 2),
        (directory.receptionist_second, directory.clinic_a, directory.a_west, 404, 0),
        (directory.doctor_token, directory.clinic_b, directory.b_east, 200, 1),
        (directory.doctor_second, directory.clinic_b, directory.a_east, 404, 0),
    ]
    engine = directory_client.app.state.workplace_directory.engine
    with engine.connect() as db:
        pid = db.scalar(text("SELECT pg_backend_pid()"))

    def probe(target):
        token, clinic, branch, status, size = target
        result = directory_client.get(roster(clinic, branch), headers=bearer(token))
        assert result.status_code == status
        body = result.json()
        assert "count" not in body
        if status == 200:
            assert (body["clinic_id"], body["branch_id"]) == (str(clinic), str(branch))
            assert len(body["items"]) == size
        else:
            assert "items" not in body

    assert engine.pool.size() == 1
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(probe, targets * 25))
    with engine.connect() as db:
        assert db.scalar(text("SELECT pg_backend_pid()")) == pid
        assert db.scalars(text("SELECT id FROM branches")).all() == []
