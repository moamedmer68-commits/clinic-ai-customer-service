"""Isolated PostgreSQL 16 fixtures for Feature 010 (PAT-01) manage patient visits."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from tests.publish_doctor_inventory.test_publication import hours
from tests.reserve_and_move_visits.conftest import (  # noqa: F401
    _seed_patient,
    _seed_staff,
    fetch_slots,
    terms_from_slot,
)
from tests.verify_clinic_directory.conftest import directory_env, identity_postgres, migrate  # noqa: F401
from tests.verify_clinic_directory.test_offerings_preview import _setup_approved_clinic, _setup_verified_doctor


@pytest.fixture
def patient_portal_env(monkeypatch, request):
    monkeypatch.setenv("PROVIDER_DISCOVERY_ENABLED", "true")
    monkeypatch.setenv("DOCTOR_INVENTORY_ENABLED", "true")
    monkeypatch.setenv("BOOKING_AUTHORITY_ENABLED", "true")
    monkeypatch.setenv("PATIENT_PORTAL_ENABLED", "true")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    env = request.getfixturevalue("directory_env")
    migrate(env.db, "upgrade", "008_manage_patient_visits")
    assert env.app.state.booking_authority is not None
    assert env.app.state.patient_portal is not None

    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo("Africa/Cairo")).date()
    day1 = today + timedelta(days=1)
    day2 = today + timedelta(days=2)

    clinic_a, branch_a = _setup_approved_clinic(env, "founder", "portal-alpha", "عيادة ألفا", "Portal Alpha", "alpha")
    clinic_b, branch_b = _setup_approved_clinic(env, "owner_b", "portal-beta", "عيادة بيتا", "Portal Beta", "beta")
    doctor = _setup_verified_doctor(env, "doctor_1", "د. سارة منصور", "Dr. Sara Mansour", "EMS-1010")

    _seed_staff(env, "receptionist_a", "موظفة الاستقبال")
    env.seed_clinic_role("receptionist_a", clinic_a, "receptionist", branch_a)
    _seed_patient(env, "patient_a", "أحمد طارق")
    _seed_patient(env, "patient_b", "منى كريم")

    branches = []
    for clinic, branch, owner, amount in [
        (clinic_a, branch_a, "founder", 30000),
        (clinic_b, branch_b, "owner_b", 35000),
    ]:
        scope = f"/clinics/{clinic}/branches/{branch}"
        env.seed_clinic_role("doctor_1", clinic, "doctor", branch)
        assignment = env.call("POST", scope + "/assignments", owner, data={
            "doctor_id": doctor, "active_from": (today - timedelta(days=1)).isoformat(),
        })
        assert assignment.status_code == 201, assignment.text
        assignment_id = assignment.json()["id"]
        service = env.call("POST", scope + "/services", owner, data={
            "doctor_branch_id": assignment_id, "consultation_type_code": "new_visit",
            "minutes": 25, "labels": {"ar": "كشف أول", "en": "First visit"}, "buffer_after": 5,
        })
        assert service.status_code == 201, service.text
        service_id = service.json()["service_id"]
        price = env.call("POST", scope + "/prices", owner, data={
            "service_id": service_id, "amount_minor": amount, "valid_from": (now - timedelta(days=1)).isoformat(),
        })
        assert price.status_code == 201, price.text
        branches.append(dict(
            clinic=clinic, branch=branch, path=scope, owner=owner,
            doctor_id=doctor, assignment=assignment_id, service=service_id,
        ))

    for branch, day in ((branches[0], day1), (branches[1], day2)):
        pub = env.call("PUT", branch["path"] + "/hours", branch["owner"],
                       data=hours(branch, day, opens="09:00", closes="13:00"), headers={"If-Match": '"1"'})
        assert pub.status_code == 200, pub.text

    return env, branches, day1, day2
