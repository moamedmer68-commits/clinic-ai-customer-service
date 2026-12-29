"""Isolated scheduling fixtures derived from the verified-directory contract."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from tests.verify_clinic_directory.conftest import directory_env, identity_postgres, migrate  # noqa: F401
from tests.verify_clinic_directory.test_offerings_preview import _setup_approved_clinic, _setup_verified_doctor


@pytest.fixture
def schedule_env(monkeypatch, request):
    monkeypatch.setenv("DOCTOR_INVENTORY_ENABLED", "true")
    env = request.getfixturevalue("directory_env")
    migrate(env.db, "upgrade", "006_publish_doctor_inventory")
    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo("Africa/Cairo")).date()
    clinic_a, branch_a = _setup_approved_clinic(env, "founder", "inventory-alpha", "عيادة ألفا", "Alpha Clinic", "alpha")
    clinic_b, branch_b = _setup_approved_clinic(env, "owner_b", "inventory-beta", "عيادة بيتا", "Beta Clinic", "beta")
    doctor = _setup_verified_doctor(env, "doctor_1", "د. سارة منصور", "Dr. Sara Mansour", "EMS-801")
    branches = []
    for clinic, branch, owner in [(clinic_a, branch_a, "founder"), (clinic_b, branch_b, "owner_b")]:
        path = f"/clinics/{clinic}/branches/{branch}"
        env.seed_clinic_role("doctor_1", clinic, "doctor", branch)
        result = env.call("POST", path + "/assignments", owner, data={
            "doctor_id": doctor, "active_from": (today - timedelta(days=1)).isoformat(),
        })
        assert result.status_code == 201, result.text
        assignment = result.json()["id"]
        result = env.call("POST", path + "/services", owner, data={
            "doctor_branch_id": assignment, "consultation_type_code": "follow_up", "minutes": 25,
            "labels": {"ar": "متابعة", "en": "Follow-up"}, "buffer_after": 5,
        })
        assert result.status_code == 201, result.text
        service = result.json()["service_id"]
        result = env.call("POST", path + "/prices", owner, data={
            "service_id": service, "amount_minor": 27500, "valid_from": (now - timedelta(days=1)).isoformat(),
        })
        assert result.status_code == 201, result.text
        branches.append(dict(clinic=clinic, branch=branch, path=path, owner=owner, assignment=assignment, service=service))
    return env, branches, today + timedelta(days=1)
