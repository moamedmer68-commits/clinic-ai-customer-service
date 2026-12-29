"""Isolated PostgreSQL 16 fixtures for Feature 014 (AI-01 + AI-02) grounded clinic reception."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4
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


def draft_and_publish_doc(
    env,
    clinic_id: str,
    *,
    drafter: str,
    approver: str,
    source_key: str,
    title: str,
    content: str,
    locale: str = "ar-EG",
    branch_id: str | None = None,
):
    draft = env.call(
        "POST",
        f"/clinics/{clinic_id}/knowledge",
        drafter,
        data={
            "source_key": source_key,
            "title": title,
            "locale": locale,
            "content": content,
            "branch_id": branch_id,
            "audience": "patient",
        },
    )
    assert draft.status_code == 201, draft.text
    doc = draft.json()["document"]
    pub = env.call(
        "POST",
        f"/clinics/{clinic_id}/knowledge/{doc['id']}/publish",
        approver,
        data={"review_note": "Verified against approved clinic handbook"},
        headers={"If-Match": f'"{doc["version"]}"'},
        key=f"pub-{uuid4().hex}",
    )
    assert pub.status_code == 200, pub.text
    return pub.json()["document"]


def enable_receptionist(
    env,
    clinic_id: str,
    actor: str,
    *,
    proposals_enabled: bool = True,
    fallback_phone: str = "+20227359999",
    spend_ceiling_micros: int = 500_000,
    model_key: str = "deterministic-only",
):
    res = env.call(
        "PUT",
        f"/clinics/{clinic_id}/receptionist",
        actor,
        data={
            "languages": ["ar-EG", "en-EG"],
            "policy": {
                "greeting_ar": "أهلاً بك في استقبال العيادة المعتمد.",
                "greeting_en": "Welcome to the approved clinic reception assistant.",
                "support_hours": "09:00-21:00 Africa/Cairo",
                "tone": "warm_formal",
                "fallback_phone": fallback_phone,
                "proposals_enabled": proposals_enabled,
                "spend_ceiling_micros": spend_ceiling_micros,
            },
            "model_key": model_key,
            "handoff_target": "clinic_reception_desk",
            "enabled": True,
        },
        key=f"cfg-{uuid4().hex}",
    )
    assert res.status_code == 200, res.text
    return res.json()["config"]


@pytest.fixture
def assistant_env(monkeypatch, request):
    monkeypatch.setenv("PROVIDER_DISCOVERY_ENABLED", "true")
    monkeypatch.setenv("DOCTOR_INVENTORY_ENABLED", "true")
    monkeypatch.setenv("BOOKING_AUTHORITY_ENABLED", "true")
    monkeypatch.setenv("PATIENT_PORTAL_ENABLED", "true")
    monkeypatch.setenv("AI_RECEPTIONIST_ENABLED", "true")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    env = request.getfixturevalue("directory_env")
    migrate(env.db, "upgrade", "012_ground_clinic_reception")
    assert env.app.state.booking_authority is not None
    assert env.app.state.patient_portal is not None
    assert env.app.state.grounded_reception is not None

    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo("Africa/Cairo")).date()
    tomorrow = today + timedelta(days=1)

    clinic_a, branch_a1 = _setup_approved_clinic(env, "founder", "ai-alpha", "عيادة النيل", "Nile Clinic", "nile")
    clinic_b, branch_b1 = _setup_approved_clinic(env, "owner_b", "ai-beta", "عيادة المعادي", "Maadi Clinic", "maadi")

    # Second active branch in Clinic A (Zamalek) for branch disambiguation & pricing tests
    br2 = env.call(
        "POST",
        f"/clinics/{clinic_a}/branches",
        "founder",
        data={
            "code": "zamalek",
            "name_ar": "فرع الزمالك",
            "name_en": "Zamalek Branch",
            "area_code": "cairo-nasr",
            "public_phone": "+20227350014",
            "tz": "Africa/Cairo",
            "address": {"street_en": "26 July St"},
        },
    )
    assert br2.status_code == 201, br2.text
    branch_a2 = br2.json()["id"]
    fid_a2 = env.upload_accepted_file("founder", "clinic_license", clinic_id=clinic_a)
    ver_a2 = env.call("POST", "/verifications", "founder", data={
        "clinic_id": clinic_a, "branch_id": branch_a2, "file_id": fid_a2,
    })
    assert ver_a2.status_code == 201, ver_a2.text
    dec_a2 = env.call(
        "POST",
        f"/admin/verifications/{ver_a2.json()['id']}/decision",
        "super_admin",
        data={"decision": "approved", "reason_code": "approved"},
        headers={"If-Match": '"1"'},
    )
    assert dec_a2.status_code == 200, dec_a2.text

    # Two distinct doctors with the SAME display name ("د. أحمد منصور" / "Dr. Ahmed Mansour") for E01 & US2!
    # Plus one shared verified doctor ("د. سارة كريم" / "Dr. Sara Karim") across Clinic A and Clinic B for E02!
    for name, label in (
        ("doctor_ahmed_1", "د. أحمد منصور (نيل)"),
        ("doctor_ahmed_2", "د. أحمد منصور (زمالك)"),
        ("doctor_shared", "د. سارة كريم"),
        ("manager_a", "طارق شريف"),
        ("manager_b", "منى فؤاد"),
        ("receptionist_a", "ندى مصطفى"),
    ):
        if name not in env.actors:
            _seed_staff(env, name, label)
    for pname, plabel in (("patient_p", "سلمى خالد"), ("patient_q", "عمر حسن")):
        if pname not in env.actors:
            _seed_patient(env, pname, plabel)

    doc_ahmed_1 = _setup_verified_doctor(env, "doctor_ahmed_1", "د. أحمد منصور", "Dr. Ahmed Mansour", "EMS-1401")
    doc_ahmed_2 = _setup_verified_doctor(env, "doctor_ahmed_2", "د. أحمد منصور", "Dr. Ahmed Mansour", "EMS-1402")
    doc_shared = _setup_verified_doctor(env, "doctor_shared", "د. سارة كريم", "Dr. Sara Karim", "EMS-1403")

    env.seed_clinic_role("manager_a", clinic_a, "clinic_manager", branch_a1)
    env.seed_clinic_role("manager_a", clinic_a, "clinic_manager", branch_a2)
    env.seed_clinic_role("receptionist_a", clinic_a, "receptionist", branch_a1)
    env.seed_clinic_role("manager_b", clinic_b, "clinic_manager", branch_b1)

    def _provision(clinic, branch, owner, doc_actor, doc_id, amount_minor, opens, closes, *, rev="1"):
        scope = f"/clinics/{clinic}/branches/{branch}"
        env.seed_clinic_role(doc_actor, clinic, "doctor", branch)
        assign = env.call(
            "POST",
            scope + "/assignments",
            owner,
            data={"doctor_id": doc_id, "active_from": (today - timedelta(days=1)).isoformat()},
        )
        assert assign.status_code == 201, assign.text
        assign_id = assign.json()["id"]
        svc = env.call(
            "POST",
            scope + "/services",
            owner,
            data={
                "doctor_branch_id": assign_id,
                "consultation_type_code": "new_visit",
                "minutes": 20,
                "labels": {"ar": "كشف عيادة", "en": "Clinic Consultation"},
                "buffer_after": 10,
            },
        )
        assert svc.status_code == 201, svc.text
        service_id = svc.json()["service_id"]
        price = env.call(
            "POST",
            scope + "/prices",
            owner,
            data={
                "service_id": service_id,
                "amount_minor": amount_minor,
                "valid_from": (now - timedelta(days=1)).isoformat(),
            },
        )
        assert price.status_code == 201, price.text
        cfg = dict(
            clinic=clinic,
            branch=branch,
            path=scope,
            owner=owner,
            doctor_id=doc_id,
            assignment=assign_id,
            service=service_id,
            amount_minor=amount_minor,
        )
        pub = env.call(
            "PUT",
            scope + "/hours",
            owner,
            data=hours(cfg, tomorrow, opens=opens, closes=closes),
            headers={"If-Match": f'"{rev}"'},
        )
        assert pub.status_code == 200, pub.text
        return cfg

    # Branch A1 (Nile): Ahmed 1 (200 EGP, 10:00-12:00) + Ahmed 2 (250 EGP, 18:00-20:00 -> includes 19:00 / 7 PM!)
    # Branch A2 (Zamalek): Ahmed 2 (300 EGP, 15:00-17:00) + Shared Sara (350 EGP, 14:00-16:00)
    # Branch B1 (Maadi): Shared Sara (400 EGP, 16:00-18:00) — non-overlapping hours, cross-clinic busy overlap tested in E02!
    a1_ahmed1 = _provision(clinic_a, branch_a1, "founder", "doctor_ahmed_1", doc_ahmed_1, 20000, "10:00", "12:00", rev="1")
    a1_ahmed2 = _provision(clinic_a, branch_a1, "founder", "doctor_ahmed_2", doc_ahmed_2, 25000, "18:00", "20:00", rev="2")
    a2_ahmed2 = _provision(clinic_a, branch_a2, "founder", "doctor_ahmed_2", doc_ahmed_2, 30000, "15:00", "17:00", rev="1")
    a2_shared = _provision(clinic_a, branch_a2, "founder", "doctor_shared", doc_shared, 35000, "14:00", "16:00", rev="2")
    b1_shared = _provision(clinic_b, branch_b1, "owner_b", "doctor_shared", doc_shared, 40000, "16:00", "18:00", rev="1")

    enable_receptionist(env, clinic_a, "founder", fallback_phone="+20227350014")
    enable_receptionist(env, clinic_b, "owner_b", fallback_phone="+20225190014")

    return (
        env,
        {
            "clinic_a": clinic_a,
            "branch_a1": branch_a1,
            "branch_a2": branch_a2,
            "clinic_b": clinic_b,
            "branch_b1": branch_b1,
            "a1_ahmed1": a1_ahmed1,
            "a1_ahmed2": a1_ahmed2,
            "a2_ahmed2": a2_ahmed2,
            "a2_shared": a2_shared,
            "b1_shared": b1_shared,
        },
        tomorrow,
    )
