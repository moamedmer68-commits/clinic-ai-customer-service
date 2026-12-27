from uuid import uuid4

from sqlalchemy import text


def roster(clinic, branch):
    return f"/api/v1/clinics/{clinic}/branches/{branch}/roster"


def test_allowed_missing_and_denied_are_safe(directory, directory_client):
    headers = {"Authorization": f"Bearer {directory.receptionist_token}", "X-Request-ID": "scope-check"}
    response = directory_client.get(roster(directory.clinic_a, directory.a_east), headers=headers)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-request-id"] == "scope-check"
    assert len(response.json()["items"]) == 2
    assert all(set(item) == {"public_staff_ref", "display_name", "role_labels"} for item in response.json()["items"])
    missing = directory_client.get(roster(directory.clinic_a, uuid4()), headers=headers)
    for clinic, branch in (
        (directory.clinic_a, directory.a_west), (directory.clinic_b, directory.b_east),
        (directory.clinic_b, directory.a_east),
    ):
        denied = directory_client.get(roster(clinic, branch), headers=headers)
        assert denied.status_code == missing.status_code == 404
        assert denied.json() == missing.json()
        assert denied.headers == missing.headers


def test_identity_precedes_validation_and_both_are_audited(directory, directory_client, caplog):
    sensitive = "synthetic-foreign-marker"
    target = roster(sensitive, sensitive)
    anonymous = directory_client.get(target, headers={"X-Request-ID": "anon-malformed"})
    assert anonymous.status_code == 401
    known = directory_client.get(target, headers={
        "Authorization": f"Bearer {directory.receptionist_token}",
        "X-Request-ID": "known-malformed", "Accept-Language": "ar-EG",
    })
    assert known.status_code == 422
    assert known.json()["error"] == {"code": "validation_error", "message": "طلب غير صالح"}
    assert sensitive not in caplog.text
    with directory.postgres.migration.connect() as db:
        rows = db.execute(text(
            "SELECT request_id, reason_code, clinic_id, branch_id, resource_id FROM audit_logs "
            "WHERE request_id IN ('anon-malformed','known-malformed') ORDER BY request_id"
        )).all()
    assert rows == [
        ("anon-malformed", "unauthorized", None, None, None),
        ("known-malformed", "validation_error", None, None, None),
    ]


def test_audit_outage_blocks_roster_and_overrides_authentication(directory, directory_client):
    with directory.postgres.writer.begin() as db:
        db.execute(text("ALTER TABLE audit_logs RENAME TO unavailable_audit_logs"))
    path = roster(directory.clinic_a, directory.a_east)
    for headers in ({}, {"Authorization": f"Bearer {directory.receptionist_token}"}):
        response = directory_client.get(path, headers=headers)
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "unavailable"
