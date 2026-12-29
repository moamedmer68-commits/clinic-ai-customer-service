"""Isolated PostgreSQL 16 fixtures for Feature 013 (OPS-02) govern support cases."""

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
from tests.verify_clinic_directory.conftest import (  # noqa: F401
    Actor,
    directory_env,
    identity_postgres,
    migrate,
)
from tests.verify_clinic_directory.test_offerings_preview import (
    _setup_approved_clinic,
    _setup_verified_doctor,
)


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


def _seed_platform_actor(env, name: str, label: str, role_code: str) -> Actor:
    raw_token = f"{name}-token-{uuid4().hex}"
    csrf = f"{name}-csrf-{uuid4().hex}"
    email = f"{name}-{uuid4().hex[:6]}@caredesk.test"
    with env.db.writer.begin() as db:
        uid = db.scalar(
            text(
                "INSERT INTO users (status, display_name, email, locale, audience, verified_at) "
                "VALUES ('active', :label, :email, 'en-EG', 'platform', clock_timestamp()) RETURNING id"
            ),
            {"label": label, "email": email},
        )
        role_id = db.scalar(text("SELECT id FROM roles WHERE code = :code"), {"code": role_code})
        if role_id is None:
            labels = (
                '{"ar": "دعم المنصة", "en": "Platform Support"}'
                if role_code == "platform_support"
                else '{"ar": "مشرف المنصة", "en": "Platform Super Admin"}'
            )
            role_id = db.scalar(
                text(
                    "INSERT INTO roles (code, scope, labels) "
                    "VALUES (:code, 'platform', CAST(:labels AS jsonb)) RETURNING id"
                ),
                {"code": role_code, "labels": labels},
            )
        db.execute(
            text(
                "INSERT INTO user_roles (user_id, role_id, clinic_id, branch_id, membership_id, granted_by) "
                "VALUES (:uid, :rid, NULL, NULL, NULL, :granted_by)"
            ),
            {"uid": uid, "rid": role_id, "granted_by": env.actors["super_admin"].id},
        )
        db.execute(
            text(
                "INSERT INTO sessions (user_id, token_digest, auth_version, last_seen_at, expires_at, audience, csrf_digest) "
                "VALUES (:uid, :td, 1, clock_timestamp(), clock_timestamp() + interval '4 hours', 'platform', :cd)"
            ),
            {"uid": uid, "td": token_digest(raw_token), "cd": token_digest(csrf)},
        )
    actor = Actor(uid, email, "platform", raw_token, csrf)
    env.actors[name] = actor
    return actor


@pytest.fixture
def support_gov_env(monkeypatch, request):
    monkeypatch.setenv("PROVIDER_DISCOVERY_ENABLED", "true")
    monkeypatch.setenv("DOCTOR_INVENTORY_ENABLED", "true")
    monkeypatch.setenv("BOOKING_AUTHORITY_ENABLED", "true")
    monkeypatch.setenv("PATIENT_PORTAL_ENABLED", "true")
    monkeypatch.setenv("PRIVACY_RIGHTS_ENABLED", "true")
    monkeypatch.setenv("CLINIC_SHIFT_ENABLED", "true")
    monkeypatch.setenv("SUPPORT_GOVERNANCE_ENABLED", "true")
    monkeypatch.delenv("SUPPORT_DELIVERY_DISABLED", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    env = request.getfixturevalue("directory_env")
    migrate(env.db, "upgrade", "011_govern_support_cases")
    assert env.app.state.booking_authority is not None
    assert env.app.state.patient_portal is not None
    assert env.app.state.privacy_rights is not None
    assert env.app.state.support_governance is not None

    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo("Africa/Cairo")).date()
    shift_day = today + timedelta(days=1)

    clinic_a, branch_a1 = _setup_approved_clinic(env, "founder", "gov-alpha", "عيادة النيل", "Nile Clinic", "nile")
    clinic_b, branch_b1 = _setup_approved_clinic(env, "owner_b", "gov-beta", "عيادة المعادي", "Maadi Clinic", "maadi")

    # Add a second active branch in Clinic A without routing config (to test 503 missing fallback owner)
    br2 = env.call(
        "POST",
        f"/clinics/{clinic_a}/branches",
        "founder",
        data={
            "code": "zamalek",
            "name_ar": "فرع الزمالك",
            "name_en": "Zamalek Branch",
            "area_code": "cairo-nasr",
            "public_phone": "+20227359999",
            "tz": "Africa/Cairo",
            "address": {"street_en": "26 July St"},
        },
    )
    assert br2.status_code == 201, br2.text
    branch_a2 = br2.json()["id"]
    fid_a2 = env.upload_accepted_file("founder", "clinic_license", clinic_id=clinic_a)
    ver_a2 = env.call(
        "POST",
        "/verifications",
        "founder",
        data={"clinic_id": clinic_a, "branch_id": branch_a2, "file_id": fid_a2},
    )
    assert ver_a2.status_code == 201, ver_a2.text
    dec_a2 = env.call(
        "POST",
        f"/admin/verifications/{ver_a2.json()['id']}/decision",
        "super_admin",
        data={"decision": "approved", "reason_code": "approved"},
        headers={"If-Match": '"1"'},
    )
    assert dec_a2.status_code == 200, dec_a2.text

    doctor_1 = _setup_verified_doctor(env, "doctor_1", "د. كريم حسام", "Dr. Karim Hossam", "EMS-1301")

    for name, label in (
        ("receptionist_a", "ندى مصطفى"),
        ("receptionist_a2", "يوسف عماد"),
        ("manager_a", "طارق شريف"),
        ("receptionist_b", "عمر حسن"),
    ):
        if name not in env.actors:
            _seed_staff(env, name, label)
    for name, label in (
        ("patient_p", "سلمى خالد"),
        ("patient_q", "أحمد سامي"),
    ):
        if name not in env.actors:
            _seed_patient(env, name, label)

    _seed_platform_actor(env, "support_op", "رامي دعم", "platform_support")
    _seed_platform_actor(env, "super_admin_2", "منى مشرف", "platform_super_admin")

    env.seed_clinic_role("receptionist_a", clinic_a, "receptionist", branch_a1)
    env.seed_clinic_role("receptionist_a2", clinic_a, "receptionist", branch_a1)
    env.seed_clinic_role("manager_a", clinic_a, "clinic_manager", branch_a1)
    env.seed_clinic_role("receptionist_b", clinic_b, "receptionist", branch_b1)
    env.seed_clinic_role("doctor_1", clinic_a, "doctor", branch_a1)

    # Configure branch A1 routing (default owner: receptionist_a, shift manager: manager_a)
    cfg = env.call(
        "PUT",
        f"/clinics/{clinic_a}/branches/{branch_a1}/support-routing",
        "founder",
        data={
            "default_owner_id": str(env.actors["receptionist_a"].id),
            "shift_manager_id": str(env.actors["manager_a"].id),
            "fallback_contact_ar": "اتصل مباشرة باستقبال فرع النيل على +20227351111 (9 ص – 9 م بتوقيت القاهرة)",
            "fallback_contact_en": "Call Nile Branch reception directly at +20227351111 (09:00–21:00 Cairo time)",
            "urgent_sla_minutes": 15,
            "routine_sla_minutes": 480,
        },
    )
    assert cfg.status_code == 200, cfg.text

    # Provision a live offering + slot on Branch A1 so we can link real appointments
    scope_a1 = f"/clinics/{clinic_a}/branches/{branch_a1}"
    assign = env.call(
        "POST",
        scope_a1 + "/assignments",
        "founder",
        data={"doctor_id": doctor_1, "active_from": (today - timedelta(days=1)).isoformat()},
    )
    assert assign.status_code == 201, assign.text
    assign_id = assign.json()["id"]
    svc = env.call(
        "POST",
        scope_a1 + "/services",
        "founder",
        data={
            "doctor_branch_id": assign_id,
            "consultation_type_code": "new_visit",
            "minutes": 15,
            "labels": {"ar": "كشف باطنة", "en": "Internal medicine visit"},
            "buffer_after": 5,
        },
    )
    assert svc.status_code == 201, svc.text
    service_id = svc.json()["service_id"]
    prc = env.call(
        "POST",
        scope_a1 + "/prices",
        "founder",
        data={
            "service_id": service_id,
            "amount_minor": 35000,
            "valid_from": (now - timedelta(days=1)).isoformat(),
        },
    )
    assert prc.status_code == 201, prc.text
    branch_a1_ctx = {
        "clinic": clinic_a,
        "branch": branch_a1,
        "clinic_id": clinic_a,
        "branch_id": branch_a1,
        "path": scope_a1,
        "owner": "founder",
        "doctor_id": doctor_1,
        "assignment": assign_id,
        "service": service_id,
        "shift_day": shift_day,
    }
    pub = env.call(
        "PUT",
        scope_a1 + "/hours",
        "founder",
        data=hours(branch_a1_ctx, shift_day, opens="09:00", closes="12:00"),
        headers={"If-Match": '"1"'},
    )
    assert pub.status_code == 200, pub.text
    branch_a2_ctx = {
        "clinic_id": clinic_a,
        "branch_id": branch_a2,
        "path": f"/clinics/{clinic_a}/branches/{branch_a2}",
    }
    branch_b1_ctx = {
        "clinic_id": clinic_b,
        "branch_id": branch_b1,
        "path": f"/clinics/{clinic_b}/branches/{branch_b1}",
    }

    return {
        "env": env,
        "clinic_a": clinic_a,
        "clinic_b": clinic_b,
        "branch_a1": branch_a1_ctx,
        "branch_a2": branch_a2_ctx,
        "branch_b1": branch_b1_ctx,
        "shift_day": shift_day,
    }
