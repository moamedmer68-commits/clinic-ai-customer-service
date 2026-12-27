import json
from pathlib import Path

from sqlalchemy import text

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "workplaces.json").read_text(encoding="utf-8"))
PATH = FIXTURE["operations"]["workplaces"]["path"]


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_self_only_with_bilingual_safe_projection(directory, directory_client):
    response = directory_client.get(PATH, headers=bearer(directory.receptionist_token))
    assert response.status_code == 200
    page = response.json()
    assert set(page) == set(FIXTURE["operations"]["workplaces"]["response"])
    assert page["items"] == [{
        "clinic_id": str(directory.clinic_a), "branch_id": str(directory.a_east),
        "clinic_label": {"ar": "عيادة المثال", "en": "Example Clinic"},
        "branch_label": {"ar": "شرق", "en": "East"}, "role_codes": ["receptionist"],
    }]
    assert page["next_cursor"] is None
    assert page["permission_revision"]


def test_empty_and_stable_pagination(directory, directory_client):
    empty = directory_client.get(PATH, headers=bearer(directory.admin_token))
    assert empty.status_code == 200
    assert empty.json()["items"] == []
    headers = bearer(directory.doctor_token)
    one = directory_client.get(PATH, params={"limit": 1}, headers=headers).json()
    two = directory_client.get(PATH, params={"limit": 1, "cursor": one["next_cursor"]}, headers=headers).json()
    keys = [(i["clinic_id"], i["branch_id"]) for i in one["items"] + two["items"]]
    assert len(keys) == len(set(keys)) == 2
    assert keys == sorted(keys)
    assert two["next_cursor"] is None


def test_invalid_limits_and_authority_outage(directory, directory_client):
    headers = bearer(directory.receptionist_token)
    for limit in ("0", "51", "1.0"):
        assert directory_client.get(PATH, params={"limit": limit}, headers=headers).status_code == 422
    assert directory_client.get(PATH, params={"limit": 50}, headers=headers).status_code == 200
    with directory.postgres.writer.begin() as db:
        db.execute(text("ALTER TABLE audit_logs RENAME TO unavailable_audit_logs"))
    response = directory_client.get(PATH, headers=headers)
    assert response.status_code == 503
    assert "items" not in response.json()
