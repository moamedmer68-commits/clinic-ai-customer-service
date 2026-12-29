"""Isolated PostgreSQL 16 fixtures for Feature 009 (APT-02) booking authority."""

from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from clinic_platform.identity.crypto import token_digest
from tests.publish_doctor_inventory.test_publication import hours
from tests.verify_clinic_directory.conftest import Actor, directory_env, identity_postgres, migrate  # noqa: F401
from tests.verify_clinic_directory.test_offerings_preview import _setup_approved_clinic, _setup_verified_doctor


def _seed_staff(env, name: str, display_name: str) -> str:
    email, token, csrf = f"{name}@example.invalid", uuid4().hex, uuid4().hex
    with env.db.writer.begin() as db:
        uid = db.scalar(text("""
            INSERT INTO users (status, display_name, email, audience, verified_at)
            VALUES ('active', :display, :email, 'staff', statement_timestamp()) RETURNING id
        """), {"display": display_name, "email": email})
        db.execute(text("""
            INSERT INTO sessions (user_id, token_digest, auth_version, last_seen_at, expires_at, audience, mfa_at, csrf_digest)
            VALUES (:uid, :token, 1, statement_timestamp(), statement_timestamp() + interval '1 hour',
                'staff', statement_timestamp(), :csrf)
        """), {"uid": uid, "token": token_digest(token), "csrf": token_digest(csrf)})
    env.actors[name] = Actor(uid, email, "staff", token, csrf)
    return str(uid)


def _seed_patient(env, name: str, display_name: str) -> tuple[str, str]:
    email, token, csrf = f"{name}@example.invalid", uuid4().hex, uuid4().hex
    with env.db.writer.begin() as db:
        uid = db.scalar(text("""
            INSERT INTO users (status, display_name, email, audience, verified_at)
            VALUES ('active', :display, :email, 'patient', statement_timestamp()) RETURNING id
        """), {"display": display_name, "email": email})
        db.execute(text("""
            INSERT INTO sessions (user_id, token_digest, auth_version, last_seen_at, expires_at, audience, mfa_at, csrf_digest)
            VALUES (:uid, :token, 1, statement_timestamp(), statement_timestamp() + interval '1 hour',
                'patient', statement_timestamp(), :csrf)
        """), {"uid": uid, "token": token_digest(token), "csrf": token_digest(csrf)})
        patient_id = db.scalar(text("""
            INSERT INTO patients (user_id, display_name, status)
            VALUES (:uid, :display, 'active') RETURNING id
        """), {"uid": uid, "display": display_name})
    env.actors[name] = Actor(uid, email, "patient", token, csrf)
    return str(uid), str(patient_id)


def fetch_slots(env, branch: dict, day) -> list[dict]:
    path = branch["path"] + "/slots?" + urlencode({
        "service_id": branch["service"],
        "start_date": day.isoformat(),
        "end_date": day.isoformat(),
    })
    res = env.call("GET", path)
    assert res.status_code == 200, res.text
    return res.json()["items"]


def terms_from_slot(branch: dict, slot: dict, *, source: str = "online", clinic_patient_id: str | None = None) -> dict:
    body = {
        "slot_id": slot["id"],
        "doctor_id": slot["doctor_id"],
        "service_id": branch["service"],
        "expected_slot_version": slot["slot_version"],
        "expected_starts_at": slot["starts_at"],
        "expected_pricing_id": slot["pricing_id"],
        "expected_price_version": slot["price_version"],
        "expected_amount_minor": slot["amount_minor"],
        "expected_currency": slot["currency"],
        "expected_policy_version": slot["policy_version"],
        "agreed_to_terms": True,
        "source": source,
    }
    if clinic_patient_id is not None:
        body["clinic_patient_id"] = clinic_patient_id
    return body


def confirm_terms_from_slot(branch: dict, slot: dict) -> dict:
    return {
        "doctor_id": slot["doctor_id"],
        "service_id": branch["service"],
        "expected_slot_version": slot["slot_version"],
        "expected_starts_at": slot["starts_at"],
        "expected_pricing_id": slot["pricing_id"],
        "expected_price_version": slot["price_version"],
        "expected_amount_minor": slot["amount_minor"],
        "expected_currency": slot["currency"],
        "expected_policy_version": slot["policy_version"],
        "agreed_to_terms": True,
    }


@pytest.fixture
def booking_env(monkeypatch, request):
    monkeypatch.setenv("PROVIDER_DISCOVERY_ENABLED", "true")
    monkeypatch.setenv("DOCTOR_INVENTORY_ENABLED", "true")
    monkeypatch.setenv("BOOKING_AUTHORITY_ENABLED", "true")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    env = request.getfixturevalue("directory_env")
    migrate(env.db, "upgrade", "007_reserve_and_move_visits")
    assert env.app.state.booking_authority is not None

    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo("Africa/Cairo")).date()
    day1 = today + timedelta(days=1)
    day2 = today + timedelta(days=2)

    clinic_a, branch_a = _setup_approved_clinic(env, "founder", "booking-alpha", "عيادة ألفا", "Booking Alpha", "alpha")
    clinic_b, branch_b = _setup_approved_clinic(env, "owner_b", "booking-beta", "عيادة بيتا", "Booking Beta", "beta")
    doctor = _setup_verified_doctor(env, "doctor_1", "د. سارة منصور", "Dr. Sara Mansour", "EMS-909")

    # Seed receptionist on branch A and two distinct patients.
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

    # Publish non-overlapping schedules: Alpha on day1 (09:00-13:00), Beta on day2 (09:00-13:00).
    for branch, day in ((branches[0], day1), (branches[1], day2)):
        pub = env.call("PUT", branch["path"] + "/hours", branch["owner"],
                       data=hours(branch, day, opens="09:00", closes="13:00"), headers={"If-Match": '"1"'})
        assert pub.status_code == 200, pub.text

    return env, branches, day1, day2
