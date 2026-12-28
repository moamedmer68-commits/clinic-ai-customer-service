"""US1 tests: independent verification, namesake distinction, branch manifest and flag-off isolation."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import text

from clinic_platform.identity.crypto import token_digest
from tests.secure_account_lifecycle.conftest import TRUSTED_ORIGIN


def test_flag_off_leaves_clinic_directory_routes_unmounted(identity_postgres, monkeypatch):
    from main import create_app

    target = identity_postgres
    legacy_url = target.migration.url.update_query_dict({"options": f"-c search_path={target.schema},pg_catalog"})
    monkeypatch.setenv("PATIENT_DATABASE_URL", legacy_url.render_as_string(hide_password=False))
    monkeypatch.setenv("ACCOUNT_LIFECYCLE_ENABLED", "false")
    monkeypatch.delenv("CLINIC_DIRECTORY_ENABLED", raising=False)
    with TestClient(create_app(), base_url=TRUSTED_ORIGIN) as client:
        assert client.get("/api/v1/applications").status_code == 404
        assert client.get("/api/v1/admin/verifications").status_code == 404


def test_independent_reviewer_approves_one_complete_file_and_separates_namesakes(directory_env):
    env = directory_env

    # 1. Founder creates Clinic A with Branch 1 (draft) and adds sibling Branch 2.
    app_resp = env.call("POST", "/applications", "founder", data={
        "slug": "lotus-heart-center",
        "legal_name": "Lotus Heart Medical LLC",
        "name_ar": "مركز اللوتس للقلب",
        "name_en": "Lotus Heart Center",
        "branch": {
            "code": "nasr-east",
            "name_ar": "فرع مدينة نصر",
            "name_en": "Nasr City Branch",
            "area_code": "cairo-nasr",
            "public_phone": "+20224001100",
            "tz": "Africa/Cairo",
            "lat": 30.0561,
            "lon": 31.3301,
            "address": {"street_en": "12 Makram Ebeid", "street_ar": "١٢ مكرم عبيد"},
        },
    })
    assert app_resp.status_code == 201, app_resp.json()
    clinic_id = app_resp.json()["clinic_id"]
    branch1_id = app_resp.json()["branch_id"]

    branch2 = env.call("POST", f"/clinics/{clinic_id}/branches", "founder", data={
        "code": "maadi-west",
        "name_ar": "فرع المعادي",
        "name_en": "Maadi Branch",
        "area_code": "cairo-maadi",
        "public_phone": "+20224002200",
        "tz": "Africa/Cairo",
        "address": {"street_en": "Road 9", "street_ar": "شارع ٩"},
    })
    assert branch2.status_code == 201, branch2.json()
    branch2_id = branch2.json()["branch_id"]

    # Draft clinic is NOT public and founder has zero clinic_owner grant yet (FR-004).
    assert env.call("GET", f"/clinics/{clinic_id}/preview").status_code == 404
    with env.db.writer.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM user_roles WHERE clinic_id=:c"), {"c": clinic_id}) == 0

    # Quarantined file cannot be submitted before scan acceptance.
    quarantined = env.call("POST", "/files", "founder", data={
        "clinic_id": clinic_id,
        "object_key": "synthetic/clinic_license/unscanned.pdf",
        "purpose": "clinic_license",
        "mime": "application/pdf",
        "bytes": 1024,
        "digest": token_digest("unscanned"),
    })
    assert quarantined.status_code == 201
    assert env.call("POST", "/verifications", "founder", data={
        "clinic_id": clinic_id, "branch_id": branch1_id, "file_id": quarantined.json()["id"],
    }).status_code == 409

    # Accepted file submitted for Branch 1 ONLY.
    clinic_file = env.upload_accepted_file("founder", "clinic_license", clinic_id=clinic_id)
    ver1 = env.call("POST", "/verifications", "founder", data={
        "clinic_id": clinic_id, "branch_id": branch1_id, "file_id": clinic_file,
    })
    assert ver1.status_code == 201, ver1.json()
    ver1_id = ver1.json()["id"]

    # Self-review, non-platform reviewer, practice-affiliated admin, stale MFA & stale revision all denied (T21).
    assert env.call("POST", f"/admin/verifications/{ver1_id}/decision", "founder",
                    data={"decision": "approved", "reason_code": "self"}, headers={"If-Match": '"1"'}).status_code == 403
    env.seed_clinic_role("affiliated_admin", clinic_id, "receptionist", branch1_id)
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE users SET audience='platform' WHERE id=:id"), {"id": env.actors["affiliated_admin"].id})
        db.execute(text("UPDATE sessions SET audience='platform' WHERE user_id=:id"), {"id": env.actors["affiliated_admin"].id})
    assert env.call("POST", f"/admin/verifications/{ver1_id}/decision", "affiliated_admin",
                    data={"decision": "approved", "reason_code": "insider"}, headers={"If-Match": '"1"'}).status_code == 403

    with env.db.writer.begin() as db:
        db.execute(text("UPDATE sessions SET mfa_at=statement_timestamp()-interval '16 minutes' WHERE user_id=:id"),
                   {"id": env.actors["super_admin"].id})
    stale_mfa = env.call("POST", f"/admin/verifications/{ver1_id}/decision", "super_admin",
                         data={"decision": "approved", "reason_code": "stale"}, headers={"If-Match": '"1"'})
    assert stale_mfa.status_code == 403 and stale_mfa.json()["error"]["code"] == "mfa_required"

    with env.db.writer.begin() as db:
        db.execute(text("UPDATE sessions SET mfa_at=statement_timestamp() WHERE user_id=:id"),
                   {"id": env.actors["super_admin"].id})
    assert env.call("POST", f"/admin/verifications/{ver1_id}/decision", "super_admin",
                    data={"decision": "approved", "reason_code": "bad_rev"}, headers={"If-Match": '"99"'}).status_code == 412

    # Decline first -> founder corrects and resubmits without gaining any role (FR-004).
    declined = env.call("POST", f"/admin/verifications/{ver1_id}/decision", "super_admin",
                        data={"decision": "declined", "reason_code": "blurry_scan"}, headers={"If-Match": '"1"'})
    assert declined.status_code == 200 and declined.json()["status"] == "declined"
    with env.db.writer.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM user_roles WHERE clinic_id=:c AND user_id=:u"),
                         {"c": clinic_id, "u": env.actors["founder"].id}) == 0

    clinic_file_v2 = env.upload_accepted_file("founder", "clinic_license", clinic_id=clinic_id)
    ver1_resub = env.call("POST", "/verifications", "founder", data={
        "clinic_id": clinic_id, "branch_id": branch1_id, "file_id": clinic_file_v2,
    })
    assert ver1_resub.status_code == 201
    ver1_resub_id = ver1_resub.json()["id"]

    # Independent super-admin approves Branch 1 ONLY -> founder gets clinic_owner grant; Branch 2 stays unapproved.
    approved = env.call("POST", f"/admin/verifications/{ver1_resub_id}/decision", "super_admin",
                        data={"decision": "approved", "reason_code": "verified_manifest"}, headers={"If-Match": '"1"'})
    assert approved.status_code == 200, approved.json()
    branch1_approved_rev = approved.json()["branch_revision"]
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE sessions SET audience='staff' WHERE user_id=:id"), {"id": env.actors["founder"].id})

    # 2. Two doctors share the exact same Arabic & English name (T01 / SC-001).
    qual_file = env.upload_accepted_file("doctor_1", "qualification_proof")
    doc1 = env.call("POST", "/doctor-profiles", "doctor_1", data={
        "name_ar": "د. سارة منصور",
        "name_en": "Dr. Sara Mansour",
        "issuer": "EMS-EG",
        "license_number": "EMS-10001",
        "gender": "female",
        "specializations": [{"code": "cardiology", "is_primary": True}],
        "qualifications": [{"title": "MD Cardiology", "institution": "Cairo University", "year": 2018, "file_id": qual_file}],
    })
    doc2 = env.call("POST", "/doctor-profiles", "doctor_2", data={
        "name_ar": "د. سارة منصور",
        "name_en": "Dr. Sara Mansour",
        "issuer": "EMS-EG",
        "license_number": "EMS-20002",
        "gender": "female",
        "specializations": [{"code": "dermatology", "is_primary": True}],
        "qualifications": [{"title": "MD Dermatology", "institution": "Alexandria University", "year": 2019}],
    })
    assert doc1.status_code == 201 and doc2.status_code == 201
    doc1_id, doc2_id = doc1.json()["doctor_id"], doc2.json()["doctor_id"]
    assert doc1_id != doc2_id

    # Verify ONLY doctor_1 (leave doctor_2 pending).
    d1_lic = env.upload_accepted_file("doctor_1", "doctor_license")
    dv1 = env.call("POST", "/verifications", "doctor_1", data={"doctor_id": doc1_id, "file_id": d1_lic})
    assert dv1.status_code == 201
    dv1_ok = env.call("POST", f"/admin/verifications/{dv1.json()['id']}/decision", "super_admin",
                      data={"decision": "approved", "reason_code": "license_valid"}, headers={"If-Match": '"1"'})
    assert dv1_ok.status_code == 200

    # Assign doctor_1 to Branch 1 with active service & price.
    env.seed_clinic_role("doctor_1", clinic_id, "doctor", branch1_id)
    now = datetime.now(timezone.utc)
    assign1 = env.call("POST", f"/clinics/{clinic_id}/branches/{branch1_id}/assignments", "founder", data={
        "doctor_id": doc1_id,
        "active_from": (now - timedelta(days=1)).date().isoformat(),
    })
    assert assign1.status_code == 201, assign1.json()
    svc1 = env.call("POST", f"/clinics/{clinic_id}/branches/{branch1_id}/services", "founder", data={
        "doctor_branch_id": assign1.json()["id"],
        "consultation_type_code": "new_visit",
        "labels": {"ar": "كشف قلب", "en": "Cardiology visit"},
        "minutes": 30,
    })
    assert svc1.status_code == 201, svc1.json()
    price1 = env.call("POST", f"/clinics/{clinic_id}/branches/{branch1_id}/prices", "founder", data={
        "service_id": svc1.json()["service_id"],
        "amount_minor": 65000,
        "currency": "EGP",
        "valid_from": (now - timedelta(hours=1)).isoformat(),
    })
    assert price1.status_code == 201, price1.json()

    # Public preview shows ONLY Branch 1 and doctor_1; never Branch 2, doctor_2, license or source files!
    preview = env.call("GET", f"/clinics/{clinic_id}/preview", locale="ar-EG")
    assert preview.status_code == 200, preview.json()
    body = preview.json()
    assert [b["id"] for b in body["branches"]] == [branch1_id]
    assert branch2_id not in preview.text
    assert [d["doctor_id"] for d in body["branches"][0]["doctors"]] == [doc1_id]
    assert doc2_id not in preview.text
    assert qual_file not in preview.text and d1_lic not in preview.text and "EMS-10001" not in preview.text
    assert body["branches"][0]["doctors"][0]["qualifications"] == [
        {"title": "MD Cardiology", "institution": "Cairo University", "year": 2018}
    ]

    # Replacing/editing Branch 1 after approval invalidates publication until re-reviewed!
    edited = env.call("PATCH", f"/clinics/{clinic_id}/branches/{branch1_id}", "founder",
                      data={"public_phone": "+20224009999"}, headers={"If-Match": f'"{branch1_approved_rev}"'})
    assert edited.status_code == 200 and edited.json()["approved_revision"] is None
    assert env.call("GET", f"/clinics/{clinic_id}/preview").status_code == 404
