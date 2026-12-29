"""Isolated PostgreSQL 16 fixtures for Feature 018 (PAT-03 delegate patient access & P05 favorites)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from clinic_platform.identity.crypto import token_digest
from tests.publish_doctor_inventory.test_publication import hours
from tests.reserve_and_move_visits.conftest import (  # noqa: F401
    _seed_patient,
    _seed_staff,
    fetch_slots,
    terms_from_slot,
)
from tests.verify_clinic_directory.conftest import directory_env, identity_postgres, migrate  # noqa: F401
from tests.verify_clinic_directory.test_offerings_preview import _setup_approved_clinic, _setup_verified_doctor


def seed_evidence_file(env, owner_actor: str, *, scan_state: str = "accepted", purpose: str = "delegation_evidence") -> str:
    """Seed a synthetic file row owned by the caller in the isolated PostgreSQL schema."""
    owner_id = env.actors[owner_actor].id
    obj_key = f"synthetic/{purpose}/{uuid4().hex}.pdf"
    with env.db.writer.begin() as db:
        file_id = db.scalar(
            text("""
                INSERT INTO files (owner_id, object_key, purpose, mime, bytes, digest, scan_state, expires_at)
                VALUES (:owner, :key, :purpose, 'application/pdf', 2048, :digest, :state, clock_timestamp() + interval '30 days')
                RETURNING id
            """),
            {
                "owner": owner_id,
                "key": obj_key,
                "purpose": purpose,
                "digest": token_digest(obj_key),
                "state": scan_state,
            },
        )
    return str(file_id)


def patient_id_for(env, actor_name: str) -> str:
    with env.db.writer.connect() as db:
        pid = db.scalar(
            text("SELECT id FROM patients WHERE user_id = :uid"),
            {"uid": env.actors[actor_name].id},
        )
    assert pid is not None
    return str(pid)


def delegated_book_payload(branch: dict, slot: dict, *, delegation_id: str, beneficiary_patient_id: str) -> dict:
    return {
        "delegation_id": delegation_id,
        "beneficiary_patient_id": beneficiary_patient_id,
        "slot_id": slot["id"],
        "service_id": branch["service"],
        "doctor_id": branch["doctor_id"],
        "expected_slot_version": slot["slot_version"],
        "expected_starts_at": slot["starts_at"],
        "expected_ends_at": slot["ends_at"],
        "expected_pricing_id": slot["pricing_id"],
        "expected_price_version": slot["price_version"],
        "expected_amount_minor": slot["amount_minor"],
        "expected_currency": slot["currency"],
        "expected_policy_version": slot["policy_version"],
        "source": "online",
    }


@pytest.fixture
def delegation_env(monkeypatch, request):
    monkeypatch.setenv("PROVIDER_DISCOVERY_ENABLED", "true")
    monkeypatch.setenv("DOCTOR_INVENTORY_ENABLED", "true")
    monkeypatch.setenv("BOOKING_AUTHORITY_ENABLED", "true")
    monkeypatch.setenv("PATIENT_PORTAL_ENABLED", "true")
    monkeypatch.setenv("PRIVACY_RIGHTS_ENABLED", "true")
    monkeypatch.setenv("DELEGATED_ACCESS_ENABLED", "true")
    monkeypatch.delenv("PATIENT_FAVORITES_ENABLED", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    env = request.getfixturevalue("directory_env")
    migrate(env.db, "upgrade", "016_delegate_patient_access")
    assert env.app.state.delegated_access is not None
    assert env.app.state.privacy_rights is not None

    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo("Africa/Cairo")).date()
    day1 = today + timedelta(days=1)
    day2 = today + timedelta(days=2)

    clinic_a, branch_a = _setup_approved_clinic(
        env, "founder", "delegation-alpha", "عيادة العائلة ألفا", "Family Clinic Alpha", "alpha"
    )
    clinic_b, branch_b = _setup_approved_clinic(
        env, "owner_b", "delegation-beta", "عيادة العائلة بيتا", "Family Clinic Beta", "beta"
    )
    doctor_1 = _setup_verified_doctor(env, "doctor_1", "د. سارة منصور", "Dr. Sara Mansour", "EMS-1801")
    doctor_2 = _setup_verified_doctor(env, "doctor_2", "د. كريم فؤاد", "Dr. Karim Fouad", "EMS-1802")

    _seed_patient(env, "beneficiary", "ندى حسن")
    _seed_patient(env, "delegate", "عمر حسن")
    _seed_patient(env, "unrelated_shared_phone", "يوسف سامي")
    _seed_patient(env, "outsider_patient", "ريم عادل")

    # Give beneficiary and unrelated_shared_phone the exact same phone number (T15 shared-phone test)
    with env.db.writer.begin() as db:
        db.execute(
            text("UPDATE users SET phone = '+201009998877' WHERE id IN (:u1, :u2)"),
            {"u1": env.actors["beneficiary"].id, "u2": env.actors["unrelated_shared_phone"].id},
        )

    branches = []
    for clinic, branch, owner, doc_actor, doc_id, amount in [
        (clinic_a, branch_a, "founder", "doctor_1", doctor_1, 35000),
        (clinic_b, branch_b, "owner_b", "doctor_2", doctor_2, 42000),
    ]:
        scope = f"/clinics/{clinic}/branches/{branch}"
        env.seed_clinic_role(doc_actor, clinic, "doctor", branch)
        assignment = env.call("POST", scope + "/assignments", owner, data={
            "doctor_id": doc_id, "active_from": (today - timedelta(days=1)).isoformat(),
        })
        assert assignment.status_code == 201, assignment.text
        assignment_id = assignment.json()["id"]
        service = env.call("POST", scope + "/services", owner, data={
            "doctor_branch_id": assignment_id, "consultation_type_code": "new_visit",
            "minutes": 20, "labels": {"ar": "كشف أسرة", "en": "Family Consultation"}, "buffer_after": 0,
        })
        assert service.status_code == 201, service.text
        service_id = service.json()["service_id"]
        price = env.call("POST", scope + "/prices", owner, data={
            "service_id": service_id, "amount_minor": amount, "valid_from": (now - timedelta(days=1)).isoformat(),
        })
        assert price.status_code == 201, price.text
        branches.append({
            "clinic": clinic,
            "branch": branch,
            "path": scope,
            "owner": owner,
            "doctor_id": doc_id,
            "assignment": assignment_id,
            "service": service_id,
        })

    for branch, day in ((branches[0], day1), (branches[1], day2)):
        pub = env.call(
            "PUT",
            branch["path"] + "/hours",
            branch["owner"],
            data=hours(branch, day, opens="09:00", closes="18:00"),
            headers={"If-Match": '"1"'},
        )
        assert pub.status_code == 200, pub.text

    return env, branches, day1, day2
