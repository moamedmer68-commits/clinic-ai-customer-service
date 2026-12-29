"""Isolated PostgreSQL 16 fixtures for Feature 017 (Extend local discovery)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text

from clinic_platform.identity.crypto import token_digest
from tests.discover_providers.test_publication import _offer
from tests.secure_account_lifecycle.conftest import TRUSTED_ORIGIN, migrate
from tests.verify_clinic_directory.conftest import Actor, directory_env, identity_postgres  # noqa: F401
from tests.verify_clinic_directory.test_offerings_preview import _setup_approved_clinic, _setup_verified_doctor


@pytest.fixture
def local_discovery_flags(monkeypatch):
    monkeypatch.setenv("PROVIDER_DISCOVERY_ENABLED", "true")
    monkeypatch.setenv("LOCAL_DISCOVERY_ENABLED", "true")
    monkeypatch.delenv("PROVIDER_DISCOVERY_APPROVED_ALIASES", raising=False)


@pytest.fixture
def local_discovery_env(local_discovery_flags, directory_env):
    migrate(directory_env.db, "upgrade", "015_extend_local_discovery")
    assert directory_env.app.state.local_discovery is not None
    # Add a synthetic patient actor for negative-authority and completed-visit review fixtures.
    with directory_env.db.writer.begin() as db:
        uid = db.scalar(text("""
            INSERT INTO users (status, display_name, email, audience, verified_at)
            VALUES ('active', 'Synthetic patient_1', 'patient_1@example.invalid', 'patient', statement_timestamp())
            RETURNING id
        """))
        tok, csrf = uuid4().hex, uuid4().hex
        db.execute(text("""
            INSERT INTO sessions (user_id, token_digest, auth_version, last_seen_at, expires_at, audience, csrf_digest)
            VALUES (:uid, :tok, 1, statement_timestamp(), statement_timestamp() + interval '1 hour', 'patient', :csrf)
        """), {"uid": uid, "tok": token_digest(tok), "csrf": token_digest(csrf)})
        directory_env.actors["patient_1"] = Actor(uid, "patient_1@example.invalid", "patient", tok, csrf)
    with TestClient(directory_env.app, base_url=TRUSTED_ORIGIN) as client:
        yield directory_env, client


def add_approved_branch(env, owner: str, clinic_id: str, code: str, name_ar: str, name_en: str, area_code: str) -> str:
    created = env.call("POST", f"/clinics/{clinic_id}/branches", owner, data={
        "code": code,
        "name_ar": name_ar,
        "name_en": name_en,
        "area_code": area_code,
        "public_phone": "+20224002222",
        "tz": "Africa/Cairo",
        "address": {"street_en": f"{name_en} St", "street_ar": f"شارع {name_ar}"},
    })
    assert created.status_code == 201, created.text
    branch_id = created.json()["branch_id"]
    fid = env.upload_accepted_file(owner, "clinic_license", clinic_id=clinic_id)
    ver = env.call("POST", "/verifications", owner, data={
        "clinic_id": clinic_id, "branch_id": branch_id, "file_id": fid,
    })
    assert ver.status_code == 201, ver.text
    dec = env.call(
        "POST",
        f"/admin/verifications/{ver.json()['id']}/decision",
        "super_admin",
        data={"decision": "approved", "reason_code": "approved"},
        headers={"If-Match": '"1"'},
    )
    assert dec.status_code == 200, dec.text
    return branch_id


def seed_insurers(env) -> dict[str, str]:
    providers = (
        ("nextcare-eg", "نيكست كير مصر", "NextCare Egypt", True),
        ("axa-eg", "أكسا مصر", "AXA Egypt", True),
        ("retired-payer", "تأمين متوقف", "Retired Payer", False),
    )
    ids: dict[str, str] = {}
    with env.db.writer.begin() as db:
        for code, name_ar, name_en, active in providers:
            pid = db.scalar(text("""
                INSERT INTO insurance_providers (code, name_ar, name_en, active)
                VALUES (:code, :ar, :en, :active)
                RETURNING id
            """), {"code": code, "ar": name_ar, "en": name_en, "active": active})
            ids[code] = str(pid)
    return ids


def seed_completed_visit_review(
    env,
    *,
    clinic_id: str,
    branch_id: str,
    doctor_id: str,
    service_id: str,
    stars: int = 5,
    body: str = "Clear consultation and on-time visit.",
    status: str = "published",
) -> str:
    """Seed a synthetic completed appointment and attached conditional 021 review."""
    now = datetime.now(timezone.utc)
    offset_hours = 48 + (uuid4().int % 200)
    starts = now - timedelta(hours=offset_hours)
    ends = starts + timedelta(minutes=30)
    pub_ref = "CD-" + uuid4().hex[:10].upper()
    with env.db.writer.begin() as db:
        patient_user_id = env.actors["patient_1"].id
        patient_id = db.scalar(text("SELECT id FROM patients WHERE user_id = :u"), {"u": patient_user_id})
        if patient_id is None:
            patient_id = db.scalar(text("""
                INSERT INTO patients (user_id, display_name, status)
                VALUES (:u, 'Synthetic Patient One', 'active')
                RETURNING id
            """), {"u": patient_user_id})
        clinic_patient_id = db.scalar(
            text("SELECT id FROM clinic_patients WHERE clinic_id = :c AND patient_id = :p"),
            {"c": clinic_id, "p": patient_id},
        )
        if clinic_patient_id is None:
            clinic_patient_id = db.scalar(text("""
                INSERT INTO clinic_patients (clinic_id, patient_id, local_ref, display_name, status)
                VALUES (:c, :p, :ref, 'Synthetic Patient One', 'verified')
                RETURNING id
            """), {"c": clinic_id, "p": patient_id, "ref": f"PAT-{uuid4().hex[:8]}"})
        doctor_branch_id = db.scalar(
            text("SELECT doctor_branch_id FROM services WHERE id = :s"),
            {"s": service_id},
        )
        slot_id = db.scalar(text("""
            INSERT INTO appointment_slots (
                clinic_id, branch_id, doctor_id, doctor_branch_id, service_id,
                starts_at, ends_at, busy_from, busy_until, tz, status, schedule_revision
            ) VALUES (
                :c, :b, :d, :db_id, :s, :st, :en, :st, :en, 'Africa/Cairo', 'elapsed', 1
            ) RETURNING id
        """), {
            "c": clinic_id, "b": branch_id, "d": doctor_id,
            "db_id": doctor_branch_id, "s": service_id, "st": starts, "en": ends,
        })
        pricing_id = db.scalar(text("SELECT id FROM pricing WHERE service_id = :s LIMIT 1"), {"s": service_id})
        appointment_id = db.scalar(text("""
            INSERT INTO appointments (
                clinic_id, branch_id, slot_id, doctor_id, patient_id, clinic_patient_id,
                service_id, pricing_id, actor_id, public_reference, starts_at, ends_at,
                busy_from, busy_until, tz, amount_minor, currency, policy_version,
                source, status, price_version
            ) VALUES (
                :c, :b, :slot, :d, :p, :cp, :s, :pr, :act, :ref, :st, :en, :st, :en,
                'Africa/Cairo', 45000, 'EGP', 1, 'online', 'completed', 1
            ) RETURNING id
        """), {
            "c": clinic_id, "b": branch_id, "slot": slot_id, "d": doctor_id,
            "p": patient_id, "cp": clinic_patient_id, "s": service_id,
            "pr": pricing_id, "act": patient_user_id, "ref": pub_ref, "st": starts, "en": ends,
        })
        review_id = db.scalar(text("""
            INSERT INTO reviews (clinic_id, branch_id, appointment_id, stars, body, status, published_at)
            VALUES (:c, :b, :a, :stars, :body, :status, CASE WHEN :status = 'published' THEN clock_timestamp() ELSE NULL END)
            RETURNING id
        """), {"c": clinic_id, "b": branch_id, "a": appointment_id, "stars": stars, "body": body, "status": status})
    return str(review_id)


def seed_two_branch_network(env) -> dict:
    """Seed Clinic A (Maadi + Nasr City branches) and Clinic B (Dokki branch) with verified doctors & coords."""
    clinic_a, branch_maadi = _setup_approved_clinic(
        env, "founder", "nile-care", "عيادة النيل", "Nile Care Clinic", "maadi", area_code="cairo-maadi",
    )
    branch_nasr = add_approved_branch(
        env, "founder", clinic_a, "nasr-city", "فرع مدينة نصر", "Nile Care Nasr City", "cairo-nasr",
    )
    clinic_b, branch_dokki = _setup_approved_clinic(
        env, "owner_b", "giza-heart", "مركز قلب الجيزة", "Giza Heart Center", "dokki", area_code="giza-dokki",
    )

    doc_1 = _setup_verified_doctor(env, "doctor_1", "د. مريم حسن", "Dr. Mariam Hassan", "EMS-1701", "cardiology")
    doc_2 = _setup_verified_doctor(env, "doctor_2", "د. كريم عادل", "Dr. Karim Adel", "EMS-1702", "dermatology")

    svc_maadi = _offer(env, clinic_a, branch_maadi, "doctor_1", "founder", doc_1, 45000)
    svc_nasr = _offer(env, clinic_a, branch_nasr, "doctor_1", "founder", doc_1, 48000)
    svc_dokki = _offer(env, clinic_b, branch_dokki, "doctor_2", "owner_b", doc_2, 52000)

    # Set approved coordinates on all three published branches via the authorized coordinates endpoint.
    coords = (
        ("founder", clinic_a, branch_maadi, "29.960200", "31.256900"),
        ("founder", clinic_a, branch_nasr, "30.056100", "31.330100"),
        ("owner_b", clinic_b, branch_dokki, "30.038500", "31.212100"),
    )
    versions: dict[str, int] = {}
    for owner, cid, bid, lat, lon in coords:
        with env.db.writer.begin() as db:
            ver = db.scalar(text("SELECT version FROM branches WHERE id = :b"), {"b": bid})
        resp = env.call(
            "POST",
            f"/clinics/{cid}/branches/{bid}/coordinates",
            owner,
            data={"lat": lat, "lon": lon},
            headers={"If-Match": f'"{ver}"'},
        )
        assert resp.status_code == 200, resp.text
        versions[bid] = resp.json()["version"]

    insurers = seed_insurers(env)
    return {
        "clinic_a": clinic_a,
        "branch_maadi": branch_maadi,
        "branch_nasr": branch_nasr,
        "clinic_b": clinic_b,
        "branch_dokki": branch_dokki,
        "doc_1": doc_1,
        "doc_2": doc_2,
        "svc_maadi": svc_maadi,
        "svc_nasr": svc_nasr,
        "svc_dokki": svc_dokki,
        "branch_versions": versions,
        "insurers": insurers,
    }
