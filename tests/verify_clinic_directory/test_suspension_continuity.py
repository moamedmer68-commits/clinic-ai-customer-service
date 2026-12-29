"""US3 tests: licence lapse, clinic suspension, X32 isolation switch, continuity list and fail-closed audit."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from tests.verify_clinic_directory.test_offerings_preview import _setup_approved_clinic, _setup_verified_doctor


def test_x32_isolation_suspension_licence_lapse_and_staff_continuity(directory_env):
    env = directory_env
    now = datetime.now(timezone.utc)

    clinic_a, branch_a = _setup_approved_clinic(env, "founder", "continuity-a", "عيادة الاستمرار أ", "Continuity A", "a-main")
    clinic_b, branch_b = _setup_approved_clinic(env, "owner_b", "continuity-b", "عيادة الاستمرار ب", "Continuity B", "b-main")
    doc_id = _setup_verified_doctor(env, "doctor_1", "د. كريم عادل", "Dr. Karim Adel", "EMS-901")

    env.seed_clinic_role("doctor_1", clinic_a, "doctor", branch_a)
    env.seed_clinic_role("doctor_1", clinic_b, "doctor", branch_b)

    for clinic_id, branch_id, owner in ((clinic_a, branch_a, "founder"), (clinic_b, branch_b, "owner_b")):
        assign = env.call("POST", f"/clinics/{clinic_id}/branches/{branch_id}/assignments", owner, data={
            "doctor_id": doc_id, "active_from": (now - timedelta(days=2)).date().isoformat(),
        })
        assert assign.status_code == 201
        svc = env.call("POST", f"/clinics/{clinic_id}/branches/{branch_id}/services", owner, data={
            "doctor_branch_id": assign.json()["id"], "consultation_type_code": "new_visit",
            "labels": {"ar": "كشف", "en": "Visit"}, "minutes": 30,
        })
        assert svc.status_code == 201
        price = env.call("POST", f"/clinics/{clinic_id}/branches/{branch_id}/prices", owner, data={
            "service_id": svc.json()["service_id"], "amount_minor": 50000, "currency": "EGP",
            "valid_from": (now - timedelta(hours=1)).isoformat(),
        })
        assert price.status_code == 201

    # Seed booked synthetic patient obligation in Clinic A.
    with env.db.writer.begin() as db:
        db.execute(text("""
            INSERT INTO directory_continuity_obligations (clinic_id, branch_id, doctor_id, patient_ref, scheduled_at, status)
            VALUES (:c, :b, :d, 'PAT-SYN-001', statement_timestamp() + interval '1 day', 'booked')
        """), {"c": clinic_a, "b": branch_a, "d": doc_id})

    # Prime preview caches for both clinics.
    assert env.call("GET", f"/clinics/{clinic_a}/preview").status_code == 200
    assert env.call("GET", f"/clinics/{clinic_b}/preview").status_code == 200
    assert env.app.state.clinic_directory.cached_preview_count(clinic_a) == 1

    # X32: disabling publication on Clinic A synchronously evicts its cache & keeps Clinic B live!
    x32_off = env.call("POST", f"/admin/clinics/{clinic_a}/status", "super_admin", data={
        "action": "disable_publish", "reason_code": "x32_incident_hold",
    })
    assert x32_off.status_code == 200 and x32_off.json()["published"] is False
    assert env.app.state.clinic_directory.cached_preview_count(clinic_a) == 0
    assert env.call("GET", f"/clinics/{clinic_a}/preview").status_code == 404
    assert env.call("GET", f"/clinics/{clinic_b}/preview").status_code == 200

    # Authorised staff in Clinic A retain continuity list with affected bookings marked follow_up_required.
    cont = env.call("GET", f"/clinics/{clinic_a}/continuity", "founder")
    assert cont.status_code == 200, cont.json()
    assert cont.json()["booking_allowed"] is False
    assert cont.json()["items"][0]["patient_ref"] == "PAT-SYN-001"
    assert cont.json()["items"][0]["status"] == "follow_up_required"
    assert env.call("GET", f"/clinics/{clinic_a}/continuity", "outsider").status_code == 404
    assert env.call("GET", f"/clinics/{clinic_a}/continuity", "owner_b").status_code == 404

    # Re-enable X32, then test full suspension and reopen.
    assert env.call("POST", f"/admin/clinics/{clinic_a}/status", "super_admin", data={
        "action": "enable_publish", "reason_code": "x32_cleared",
    }).status_code == 200
    assert env.call("GET", f"/clinics/{clinic_a}/preview").status_code == 200

    susp = env.call("POST", f"/admin/clinics/{clinic_a}/status", "super_admin", data={
        "action": "suspend", "reason_code": "compliance_review",
    })
    assert susp.status_code == 200 and susp.json()["status"] == "suspended"
    assert env.call("GET", f"/clinics/{clinic_a}/preview").status_code == 404
    assert env.call("GET", f"/clinics/{clinic_b}/preview").status_code == 200
    assert env.call("GET", f"/clinics/{clinic_a}/continuity", "founder").status_code == 200

    reopen = env.call("POST", f"/admin/clinics/{clinic_a}/status", "super_admin", data={
        "action": "reopen", "reason_code": "review_passed",
    })
    assert reopen.status_code == 200 and reopen.json()["status"] == "active"
    assert env.call("GET", f"/clinics/{clinic_a}/preview").status_code == 200

    # Expire Clinic A's licence while cached -> preview stops immediately; Clinic B stays live (SC-003).
    with env.db.writer.begin() as db:
        db.execute(text("""
            UPDATE verifications SET expires_at = statement_timestamp() - interval '1 minute'
            WHERE clinic_id = :c
        """), {"c": clinic_a})
    assert env.call("GET", f"/clinics/{clinic_a}/preview").status_code == 404
    assert env.call("GET", f"/clinics/{clinic_b}/preview").status_code == 200
    # Continuity remains accessible to Clinic A staff during licence lapse.
    assert env.call("GET", f"/clinics/{clinic_a}/continuity", "founder").status_code == 200

    # Audit outage fails closed (503) without mutating Clinic B.
    with env.db.writer.begin() as db:
        db.execute(text("""
            CREATE FUNCTION deny_dir_audit() RETURNS trigger LANGUAGE plpgsql AS
            $$ BEGIN RAISE EXCEPTION 'synthetic audit outage'; END; $$
        """))
        db.execute(text("CREATE TRIGGER deny_dir_audit BEFORE INSERT ON audit_logs FOR EACH ROW EXECUTE FUNCTION deny_dir_audit()"))
    failed = env.call("POST", f"/admin/clinics/{clinic_b}/status", "super_admin", data={
        "action": "suspend", "reason_code": "audit_outage_test",
    })
    assert failed.status_code == 503 and "synthetic audit" not in failed.text
    with env.db.writer.connect() as db:
        assert db.scalar(text("SELECT status FROM clinics WHERE id=:c"), {"c": clinic_b}) == "active"
