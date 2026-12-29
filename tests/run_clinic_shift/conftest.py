"""Isolated PostgreSQL 16 fixtures for Feature 012 (OPS-01) run a clinic shift."""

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


def set_session_mfa(env, actor_name: str, *, fresh: bool) -> None:
    actor = env.actors[actor_name]
    digest = token_digest(actor.token)
    with env.db.writer.begin() as db:
        if fresh:
            db.execute(
                text("UPDATE sessions SET mfa_at = clock_timestamp() WHERE token_digest = :digest"),
                {"digest": digest},
            )
        else:
            db.execute(
                text("UPDATE sessions SET mfa_at = NULL WHERE token_digest = :digest"),
                {"digest": digest},
            )


def book_provisional_visit(env, branch: dict, actor: str, slot: dict, *, name: str, phone: str, source: str = "walk_in"):
    reg = env.call(
        "POST",
        branch["path"] + "/patients",
        actor,
        data={"display_name": name, "phone": phone},
        key=f"reg-{uuid4().hex}",
    )
    assert reg.status_code == 201, reg.text
    cp = reg.json()["receipt"]
    book = env.call(
        "POST",
        branch["path"] + "/appointments",
        actor,
        data={
            **terms_from_slot(branch, slot),
            "slot_id": slot["id"],
            "source": source,
            "clinic_patient_id": cp["id"],
        },
        key=f"book-{uuid4().hex}",
    )
    assert book.status_code == 201, book.text
    return cp, book.json()["receipt"]


@pytest.fixture
def clinic_shift_env(monkeypatch, request):
    monkeypatch.setenv("PROVIDER_DISCOVERY_ENABLED", "true")
    monkeypatch.setenv("DOCTOR_INVENTORY_ENABLED", "true")
    monkeypatch.setenv("BOOKING_AUTHORITY_ENABLED", "true")
    monkeypatch.setenv("CLINIC_SHIFT_ENABLED", "true")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    env = request.getfixturevalue("directory_env")
    migrate(env.db, "upgrade", "010_run_clinic_shift")
    assert env.app.state.booking_authority is not None
    assert env.app.state.clinic_shift is not None

    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo("Africa/Cairo")).date()
    shift_day = today + timedelta(days=1)

    clinic_a, branch_a1 = _setup_approved_clinic(env, "founder", "shift-alpha", "عيادة النيل", "Nile Clinic", "nile")
    clinic_b, branch_b1 = _setup_approved_clinic(env, "owner_b", "shift-beta", "عيادة المعادي", "Maadi Clinic", "maadi")

    # Add a second active branch in Clinic A to prove strict branch-level scoping inside the same clinic.
    br2 = env.call(
        "POST",
        f"/clinics/{clinic_a}/branches",
        "founder",
        data={
            "code": "zamalek",
            "name_ar": "فرع الزمالك",
            "name_en": "Zamalek Branch",
            "area_code": "cairo-nasr",
            "public_phone": "+20227350000",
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

    doctor_1 = _setup_verified_doctor(env, "doctor_1", "د. كريم حسام", "Dr. Karim Hossam", "EMS-1201")
    doctor_2 = _setup_verified_doctor(env, "doctor_2", "د. ليلى عادل", "Dr. Laila Adel", "EMS-1202")

    for name, label in (
        ("receptionist_a", "ندى مصطفى"),
        ("receptionist_a2", "يوسف عماد"),
        ("receptionist_a2_branch", "مريم فؤاد"),
        ("manager_a", "طارق شريف"),
        ("accountant_a", "هالة نبيل"),
    ):
        if name not in env.actors:
            _seed_staff(env, name, label)
    if "patient_p" not in env.actors:
        _seed_patient(env, "patient_p", "سلمى خالد")

    if "accountant" not in env.roles:
        with env.db.writer.begin() as db:
            role_id = db.scalar(text("SELECT id FROM roles WHERE code = 'accountant'"))
            if role_id is None:
                role_id = db.scalar(
                    text(
                        "INSERT INTO roles (code, scope, labels) "
                        "VALUES ('accountant', 'clinic', '{\"ar\": \"محاسب\", \"en\": \"Accountant\"}'::jsonb) "
                        "RETURNING id"
                    )
                )
            env.roles["accountant"] = role_id

    env.seed_clinic_role("receptionist_a", clinic_a, "receptionist", branch_a1)
    env.seed_clinic_role("receptionist_a2", clinic_a, "receptionist", branch_a1)
    env.seed_clinic_role("receptionist_a2_branch", clinic_a, "receptionist", branch_a2)
    env.seed_clinic_role("manager_a", clinic_a, "clinic_manager", branch_a1)
    env.seed_clinic_role("accountant_a", clinic_a, "accountant", branch_a1)
    env.seed_clinic_role("accountant_a", clinic_a, "accountant", branch_a2)

    def _provision_doctor_offering(clinic, branch, owner, doc_actor, doc_id, amount_minor, opens, closes, *, rev="1"):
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
                "minutes": 15,
                "labels": {"ar": "كشف عيادة", "en": "Clinic Visit"},
                "buffer_after": 5,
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
        )
        pub = env.call(
            "PUT",
            scope + "/hours",
            owner,
            data=hours(cfg, shift_day, opens=opens, closes=closes),
            headers={"If-Match": f'"{rev}"'},
        )
        assert pub.status_code == 200, pub.text
        return cfg

    # doctor_1 works 09:00-14:00 at branch_a1 (15 slots!), 15:00-17:00 at branch_a2, and 18:00-20:00 at clinic_b
    a1_doc1 = _provision_doctor_offering(clinic_a, branch_a1, "founder", "doctor_1", doctor_1, 20000, "09:00", "14:00", rev="1")
    a1_doc2 = _provision_doctor_offering(clinic_a, branch_a1, "founder", "doctor_2", doctor_2, 15000, "09:00", "12:00", rev="2")
    a2_doc1 = _provision_doctor_offering(clinic_a, branch_a2, "founder", "doctor_1", doctor_1, 25000, "15:00", "17:00", rev="1")
    b1_doc1 = _provision_doctor_offering(clinic_b, branch_b1, "owner_b", "doctor_1", doctor_1, 30000, "18:00", "20:00", rev="1")

    return env, {"a1_doc1": a1_doc1, "a1_doc2": a1_doc2, "a2_doc1": a2_doc1, "b1_doc1": b1_doc1}, shift_day
