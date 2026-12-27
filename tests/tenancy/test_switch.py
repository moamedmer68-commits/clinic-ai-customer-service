from sqlalchemy import text

from tests.tenancy.fixtures.withdrawal import membership_state
from tests.tenancy.test_roster import roster
from tests.tenancy.test_workplaces import PATH, bearer


def test_dual_role_switch_preserves_distinct_same_name_workplaces(directory, directory_client):
    headers = bearer(directory.doctor_token)
    assigned = directory_client.get(PATH, headers=headers).json()["items"]
    assert len(assigned) == 2
    assert assigned[0]["clinic_label"] == assigned[1]["clinic_label"]
    assert {i["clinic_id"]: i["role_codes"] for i in assigned} == {
        str(directory.clinic_a): ["clinic_manager"], str(directory.clinic_b): ["doctor"],
    }
    for clinic, branch, role in (
        (directory.clinic_a, directory.a_east, "Manager"),
        (directory.clinic_b, directory.b_east, "Doctor"),
        (directory.clinic_a, directory.a_east, "Manager"),
    ):
        result = directory_client.get(roster(clinic, branch), headers=headers).json()
        assert result["clinic_id"] == str(clinic)
        assert {label["en"] for row in result["items"] for label in row["role_labels"]} >= {role}
        if role == "Doctor":
            assert len(result["items"]) == 1
            assert result["items"][0]["role_labels"] == [{"ar": "طبيب", "en": "Doctor"}]


def test_cursor_tamper_session_locale_and_limit(directory, directory_client):
    headers = bearer(directory.doctor_token)
    start = directory_client.get(PATH, params={"limit": 1}, headers=headers)
    token = start.json()["next_cursor"]
    assert token
    params = {"limit": 1, "cursor": token}
    mismatches = (
        directory_client.get(PATH, params=params, headers=bearer(directory.doctor_second)),
        directory_client.get(PATH, params=params, headers={**headers, "Accept-Language": "ar-EG"}),
        directory_client.get(PATH, params={**params, "limit": 2}, headers=headers),
    )
    assert [response.status_code for response in mismatches] == [409, 409, 409]
    replacement = "0" if token[-1] != "0" else "1"
    forged = directory_client.get(PATH, params={**params, "cursor": token[:-1] + replacement}, headers=headers)
    assert forged.status_code == 422


def test_old_continuation_rejected_after_a_permission_window_expires(directory, directory_client):
    headers = bearer(directory.receptionist_token)
    path = roster(directory.clinic_a, directory.a_east)
    with directory.expiring_extra_permission() as wait_for_expiry:
        start = directory_client.get(path, params={"limit": 1}, headers=headers)
        assert start.status_code == 200
        cursor = start.json()["next_cursor"]
        wait_for_expiry()
    result = directory_client.get(path, params={"limit": 1, "cursor": cursor},
                                  headers={**headers, "X-Request-ID": "expired-cursor"})
    assert result.status_code == 409
    with directory.postgres.migration.connect() as db:
        evidence = db.execute(text(
            "SELECT result, clinic_id, branch_id, reason_code FROM audit_logs WHERE request_id = 'expired-cursor'"
        )).one()
    assert evidence == ("deny", directory.clinic_a, directory.a_east, "scope_changed")


def test_revoke_and_restore_cannot_reuse_prior_page(directory, directory_client):
    path = roster(directory.clinic_a, directory.a_east)
    headers = bearer(directory.doctor_token)
    old = directory_client.get(path, params={"limit": 1}, headers=headers).json()["next_cursor"]
    member, _ = directory.grants["doctor", 0]
    for state in ("suspended", "active"):
        membership_state(directory, member, state, f"switch-{state}")
    assert directory_client.get(path, params={"limit": 1, "cursor": old}, headers=headers).status_code == 409
    assert directory_client.get(path, headers=headers).status_code == 200
