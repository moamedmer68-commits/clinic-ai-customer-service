"""US2 tests: multi-practice isolation, immutable EGP pricing, T02 conflicts, T13 bilingual and X31 quarantine."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError


def _setup_approved_clinic(env, applicant: str, slug: str, name_ar: str, name_en: str, branch_code: str, *, area_code="cairo-nasr"):
    app_resp = env.call("POST", "/applications", applicant, data={
        "slug": slug,
        "legal_name": f"{name_en} LLC",
        "name_ar": name_ar,
        "name_en": name_en,
        "branch": {
            "code": branch_code,
            "name_ar": f"فرع {name_ar}",
            "name_en": f"{name_en} Main",
            "area_code": area_code,
            "public_phone": "+20224001111",
            "tz": "Africa/Cairo",
            "address": {"street_en": "Main St"},
        },
    })
    assert app_resp.status_code == 201, app_resp.json()
    clinic_id = app_resp.json()["clinic_id"]
    branch_id = app_resp.json()["branch_id"]
    fid = env.upload_accepted_file(applicant, "clinic_license", clinic_id=clinic_id)
    ver = env.call("POST", "/verifications", applicant, data={
        "clinic_id": clinic_id, "branch_id": branch_id, "file_id": fid,
    })
    assert ver.status_code == 201
    dec = env.call("POST", f"/admin/verifications/{ver.json()['id']}/decision", "super_admin",
                   data={"decision": "approved", "reason_code": "approved"}, headers={"If-Match": '"1"'})
    assert dec.status_code == 200
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE sessions SET audience='staff' WHERE user_id=:id"), {"id": env.actors[applicant].id})
    return clinic_id, branch_id


def _setup_verified_doctor(env, actor: str, name_ar: str, name_en: str, license_no: str, spec: str = "cardiology"):
    portrait = env.upload_accepted_file(actor, "doctor_portrait")
    prof = env.call("POST", "/doctor-profiles", actor, data={
        "name_ar": name_ar, "name_en": name_en, "issuer": "EMS-EG", "license_number": license_no,
        "photo_id": portrait, "specializations": [{"code": spec, "is_primary": True}],
    })
    assert prof.status_code == 201, prof.json()
    did = prof.json()["doctor_id"]
    lic = env.upload_accepted_file(actor, "doctor_license")
    ver = env.call("POST", "/verifications", actor, data={"doctor_id": did, "file_id": lic})
    assert ver.status_code == 201
    dec = env.call("POST", f"/admin/verifications/{ver.json()['id']}/decision", "super_admin",
                   data={"decision": "approved", "reason_code": "verified"}, headers={"If-Match": '"1"'})
    assert dec.status_code == 200
    return did


def test_multi_practice_edits_immutable_pricing_delegation_t02_and_x31_quarantine(directory_env):
    env = directory_env
    now = datetime.now(timezone.utc)

    clinic_a, branch_a = _setup_approved_clinic(env, "founder", "clinic-alpha", "عيادة ألفا", "Alpha Clinic", "alpha-east")
    clinic_b, branch_b = _setup_approved_clinic(env, "owner_b", "clinic-beta", "عيادة بيتا", "Beta Clinic", "beta-west")
    doc1_id = _setup_verified_doctor(env, "doctor_1", "د. سارة منصور", "Dr. Sara Mansour", "EMS-501")
    doc2_id = _setup_verified_doctor(env, "doctor_2", "د. سارة منصور", "Dr. Sara Mansour", "EMS-502", "dermatology")

    env.seed_clinic_role("manager_a", clinic_a, "clinic_manager", branch_a)
    env.seed_clinic_role("doctor_1", clinic_a, "doctor", branch_a)
    env.seed_clinic_role("doctor_1", clinic_b, "doctor", branch_b)

    # Assign doctor_1 to Clinic A (delegated=False) and Clinic B (delegated=True).
    assign_a = env.call("POST", f"/clinics/{clinic_a}/branches/{branch_a}/assignments", "manager_a", data={
        "doctor_id": doc1_id, "active_from": (now - timedelta(days=5)).date().isoformat(), "pricing_delegated": False,
    })
    assign_b = env.call("POST", f"/clinics/{clinic_b}/branches/{branch_b}/assignments", "owner_b", data={
        "doctor_id": doc1_id, "active_from": (now - timedelta(days=5)).date().isoformat(), "pricing_delegated": True,
    })
    assert assign_a.status_code == 201 and assign_b.status_code == 201

    # Remote consultation type is disabled until approved.
    remote = env.call("POST", f"/clinics/{clinic_a}/branches/{branch_a}/services", "manager_a", data={
        "doctor_branch_id": assign_a.json()["id"],
        "consultation_type_code": "telehealth",
        "labels": {"ar": "عن بعد", "en": "Remote"},
        "minutes": 20,
    })
    assert remote.status_code == 422

    # Service in Clinic A: 09:00-12:00 with 15 min buffer_after (effective buffered end 12:15).
    svc_a = env.call("POST", f"/clinics/{clinic_a}/branches/{branch_a}/services", "manager_a", data={
        "doctor_branch_id": assign_a.json()["id"],
        "consultation_type_code": "follow_up",
        "labels": {"ar": "متابعة ألفا", "en": "Alpha follow-up"},
        "minutes": 20,
        "buffer_before": 0,
        "buffer_after": 15,
        "window_start": "09:00",
        "window_end": "12:00",
    })
    assert svc_a.status_code == 201, svc_a.json()

    # T02 cross-clinic buffered conflict: 12:00-15:00 in Clinic B intersects 15-min buffer of Clinic A -> 409!
    conflict_b = env.call("POST", f"/clinics/{clinic_b}/branches/{branch_b}/services", "owner_b", data={
        "doctor_branch_id": assign_b.json()["id"],
        "consultation_type_code": "follow_up",
        "labels": {"ar": "متابعة بيتا", "en": "Beta follow-up"},
        "minutes": 20,
        "window_start": "12:00",
        "window_end": "15:00",
    })
    assert conflict_b.status_code == 409 and clinic_a not in conflict_b.text

    # Adjacent non-overlapping 12:15-15:00 in Clinic B succeeds!
    svc_b = env.call("POST", f"/clinics/{clinic_b}/branches/{branch_b}/services", "owner_b", data={
        "doctor_branch_id": assign_b.json()["id"],
        "consultation_type_code": "follow_up",
        "labels": {"ar": "متابعة بيتا", "en": "Beta follow-up"},
        "minutes": 20,
        "window_start": "12:15",
        "window_end": "15:00",
    })
    assert svc_b.status_code == 201, svc_b.json()

    # Publish initial fees in both clinics.
    p_a1 = env.call("POST", f"/clinics/{clinic_a}/branches/{branch_a}/prices", "manager_a", data={
        "service_id": svc_a.json()["service_id"], "amount_minor": 30000, "currency": "EGP",
        "valid_from": (now - timedelta(hours=2)).isoformat(),
    })
    p_b1 = env.call("POST", f"/clinics/{clinic_b}/branches/{branch_b}/prices", "owner_b", data={
        "service_id": svc_b.json()["service_id"], "amount_minor": 45000, "currency": "EGP",
        "valid_from": (now - timedelta(hours=2)).isoformat(),
    })
    assert p_a1.status_code == 201 and p_b1.status_code == 201

    # Doctor cannot edit price in Clinic A (not delegated) -> 403; CAN edit in Clinic B (delegated=True) -> 201!
    assert env.call("POST", f"/clinics/{clinic_a}/branches/{branch_a}/prices", "doctor_1", data={
        "service_id": svc_a.json()["service_id"], "amount_minor": 32000, "currency": "EGP",
        "valid_from": (now - timedelta(minutes=30)).isoformat(),
    }).status_code == 403
    assert env.call("POST", f"/clinics/{clinic_b}/branches/{branch_b}/prices", "doctor_1", data={
        "service_id": svc_b.json()["service_id"], "amount_minor": 47000, "currency": "EGP",
        "valid_from": (now - timedelta(minutes=30)).isoformat(),
    }).status_code == 201

    # Manager edits practice portrait and follow-up fee in Clinic A ONLY.
    alpha_photo = env.upload_accepted_file("manager_a", "doctor_portrait", clinic_id=clinic_a)
    svc_a2 = env.call("POST", f"/clinics/{clinic_a}/branches/{branch_a}/services", "manager_a", data={
        "doctor_branch_id": assign_a.json()["id"],
        "consultation_type_code": "follow_up",
        "labels": {"ar": "متابعة ألفا محدثة", "en": "Alpha follow-up v2"},
        "minutes": 25,
        "buffer_before": 0,
        "buffer_after": 15,
        "window_start": "09:00",
        "window_end": "12:00",
        "practice_photo_id": alpha_photo,
    })
    assert svc_a2.status_code == 201, svc_a2.json()
    p_a2 = env.call("POST", f"/clinics/{clinic_a}/branches/{branch_a}/prices", "manager_a", data={
        "service_id": svc_a2.json()["service_id"], "amount_minor": 35000, "currency": "EGP",
        "valid_from": (now - timedelta(minutes=10)).isoformat(),
    })
    assert p_a2.status_code == 201

    # Verify historical pricing is immutable in place.
    with pytest.raises(DBAPIError), env.db.writer.begin() as db:
        db.execute(text("UPDATE pricing SET amount_minor = 1 WHERE id = :id"), {"id": p_a1.json()["id"]})

    # Preview shows Clinic A's updated fee/service/portrait while Clinic B stays untouched (US2 / T13).
    prev_a_ar = env.call("GET", f"/clinics/{clinic_a}/preview", locale="ar-EG").json()
    prev_a_en = env.call("GET", f"/clinics/{clinic_a}/preview", locale="en-EG").json()
    prev_b = env.call("GET", f"/clinics/{clinic_b}/preview", locale="en-EG").json()
    assert prev_a_ar["name"] == "عيادة ألفا" and prev_a_en["name"] == "Alpha Clinic"
    doc_a = prev_a_en["branches"][0]["doctors"][0]
    doc_b = prev_b["branches"][0]["doctors"][0]
    assert doc_a["services"][0]["price"]["amount_minor"] == 35000
    assert doc_a["services"][0]["labels"]["en"] == "Alpha follow-up v2"
    assert doc_b["services"][0]["price"]["amount_minor"] == 47000
    assert doc_b["services"][0]["labels"]["en"] == "Beta follow-up"
    assert doc_a["photo_key"] != doc_b["photo_key"]

    # X31 schedule import preview quarantines ambiguous namesakes and malformed rows before publish.
    imp = env.call("POST", f"/clinics/{clinic_a}/branches/{branch_a}/schedule-imports/preview", "manager_a", data={
        "rows": [
            {"doctor_id": doc1_id, "start_time": "09:00", "end_time": "12:00", "minutes": 20, "tz": "Africa/Cairo"},
            {"doctor_name": "Dr. Sara Mansour", "start_time": "10:00", "end_time": "12:00", "minutes": 20},
            {"doctor_id": doc2_id, "start_time": "10:00", "end_time": "12:00", "minutes": 20},
            {"doctor_id": doc1_id, "start_time": "14:00", "end_time": "12:00", "minutes": 20},
        ],
    })
    assert imp.status_code == 200, imp.json()
    assert imp.json()["accepted_count"] == 1
    assert imp.json()["quarantined_count"] == 3
    reasons = [row["reason_code"] for row in imp.json()["quarantined"]]
    assert reasons == ["ambiguous_doctor_name", "unassigned_or_unverified_doctor", "invalid_hours"]
    with env.db.writer.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM directory_schedule_import_quarantine WHERE clinic_id=:c"), {"c": clinic_a}) == 3
