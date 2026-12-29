from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from sqlalchemy import text

from clinic_platform.tenancy import repository, service
from tests.tenancy.fixtures.withdrawal import membership_state, new_manager_membership, revoke_link
from tests.tenancy.test_roster import roster
from tests.tenancy.test_workplaces import PATH, bearer


def test_twenty_independent_withdrawals_deny_both_first_requests(directory, directory_client):
    primary, secondary = [bearer(t) for t in (directory.doctor_token, directory.doctor_second)]
    path_a = roster(directory.clinic_a, directory.a_east)
    path_b = roster(directory.clinic_b, directory.b_east)
    member, _ = directory.grants["doctor", 0]
    for step in range(20):
        first = directory_client.get(path_a, params={"limit": 1}, headers=primary)
        assert first.status_code == 200
        cursor = first.json()["next_cursor"]
        assert cursor
        assert directory_client.get(path_a, headers=secondary).status_code == 200
        membership_state(directory, member, "revoked", f"withdraw-{step}")
        for headers in (primary, secondary):
            denied = directory_client.get(path_a, params={"limit": 1, "cursor": cursor}, headers=headers)
            assert denied.status_code == 404 and "items" not in denied.json()
            assert directory_client.get(path_b, headers=headers).status_code == 200
        if step < 19:
            member = new_manager_membership(directory, f"grant-replacement-{step}")


@pytest.mark.parametrize("boundary", ["buffered_read", "audit_insert"])
def test_in_flight_read_rechecks_after_withdrawal(directory, directory_client, monkeypatch, boundary):
    read, resume = Event(), Event()
    target, attribute = (
        (repository, "roster") if boundary == "buffered_read" else (service, "record_decision")
    )
    original = getattr(target, attribute)

    def pause_at_boundary(*args, **kwargs):
        rows = original(*args, **kwargs) if boundary == "buffered_read" else None
        if not read.is_set():
            read.set()
            assert resume.wait(10)
        return rows if boundary == "buffered_read" else original(*args, **kwargs)

    monkeypatch.setattr(target, attribute, pause_at_boundary)
    member, _ = directory.grants["doctor", 0]
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(
            directory_client.get, roster(directory.clinic_a, directory.a_east),
            headers=bearer(directory.doctor_token),
        )
        try:
            assert read.wait(10)
            membership_state(directory, member, "suspended", "in-flight-suspension")
        finally:
            resume.set()
        denied = pending.result(timeout=10)
    assert denied.status_code == 404
    assert "items" not in denied.json()


def test_clinic_role_and_permission_suspensions_are_local(directory, directory_client):
    token = bearer(directory.doctor_token)
    a = roster(directory.clinic_a, directory.a_east)
    b = roster(directory.clinic_b, directory.b_east)
    updates = [
        ("UPDATE clinics SET status = 'suspended' WHERE id = :id",
         "UPDATE clinics SET status = 'active' WHERE id = :id", directory.clinic_a),
        ("UPDATE roles SET enabled = false WHERE id = :id",
         "UPDATE roles SET enabled = true WHERE id = :id", directory.role_ids["clinic_manager"]),
        ("UPDATE role_permissions SET valid_until = now() WHERE role_id = :id",
         "UPDATE role_permissions SET valid_until = NULL WHERE role_id = :id", directory.role_ids["clinic_manager"]),
    ]
    for withdraw, restore, subject in updates:
        with directory.postgres.writer.begin() as db:
            db.execute(text(withdraw), {"id": subject})
        assert directory_client.get(a, headers=token).status_code == 404
        assert directory_client.get(b, headers=token).status_code == 200
        with directory.postgres.writer.begin() as db:
            db.execute(text(restore), {"id": subject})
        assert directory_client.get(a, headers=token).status_code == 200


def test_withdrawn_link_invalidates_both_projected_sessions(directory, directory_client):
    revoke_link(directory, directory.clinician_id, "withdraw-link")
    for token in (directory.doctor_token, directory.doctor_second):
        assert directory_client.get(PATH, headers=bearer(token)).status_code == 401
