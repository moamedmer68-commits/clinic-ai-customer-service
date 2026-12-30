from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from main import create_app
from tests.reconcile_clinic_payments.conftest import create_hold, open_checkout, simulate
from tests.reserve_and_move_visits.conftest import confirm_terms_from_slot, fetch_slots
from tests.run_clinic_shift.conftest import clinic_shift_env, directory_env, identity_postgres, migrate, set_session_mfa


def test_t19_existing_visit_is_manageable_after_failed_subscription_renewal(monkeypatch, request):
    for flag in ("SANDBOX_PAYMENTS", "PATIENT_PORTAL", "PRIVACY_RIGHTS", "PLATFORM_ADMIN"):
        monkeypatch.setenv(f"{flag}_ENABLED", "true")
    monkeypatch.delenv("SUBSCRIPTIONS_ENABLED", raising=False)
    monkeypatch.setenv("SANDBOX_PAYMENTS_SIGNING_SECRET", uuid4().hex)
    env, branches, day = request.getfixturevalue("clinic_shift_env")
    migrate(env.db, "upgrade", "head")
    branch = branches["a2_doc1"]
    clinic = branch["clinic"]
    hold = create_hold(env, branch, day)
    patient_payment = open_checkout(env, branch, hold)
    simulate(env, patient_payment, "captured")
    confirmed = env.call("POST", f"/me/payments/{patient_payment['id']}/confirm", "patient_p")
    assert confirmed.status_code == 200 and confirmed.json()["state"] == "confirmed"
    assert env.call("GET", "/admin/platform/subscriptions", "super_admin").status_code == 404

    monkeypatch.setenv("SUBSCRIPTIONS_ENABLED", "true")
    app = create_app()
    with TestClient(app):
        env.app = app
        set_session_mfa(env, "founder", fresh=True)
        route = f"/clinics/{clinic}/subscription"

        def open_invoice(plan):
            preview = env.call("POST", route + "/preview", "founder",
                               data={"plan_code": plan, "renewal_opt_in": True})
            assert preview.status_code == 200, preview.text
            quote = preview.json()
            response = env.call("POST", route + "/checkout", "founder",
                                data={"quote_id": quote["id"], "agreed_to_terms": True},
                                headers={"If-Match": f'"{quote["version"]}"'})
            assert response.status_code == 200, response.text
            return route + "/invoices/" + response.json()["invoice_id"] + "/simulate"

        first_invoice = open_invoice("basic")
        paid = env.call("POST", first_invoice, "founder", data={"outcome": "captured"})
        assert paid.json()["status"] == "paid", paid.text
        view = env.call("GET", "/admin/platform/subscriptions", "super_admin")
        assert view.status_code == 200, view.text
        assert any(row["clinic_id"] == clinic and row["state"] == "active" for row in view.json()["items"])
        assert env.call("GET", "/admin/platform/subscriptions", "founder").status_code in (401, 403)
        with env.db.writer.begin() as db:
            db.execute(text("UPDATE subscriptions SET period_start = now() - interval '31 days', "
                            "period_end = now() - interval '1 day' WHERE clinic_id = :clinic"), {"clinic": clinic})

        renewal_invoice = open_invoice("basic")
        failed = env.call("POST", renewal_invoice, "founder", data={"outcome": "failed"})
        assert failed.json()["status"] == "failed", failed.text
        with env.db.writer.begin() as db:
            db.execute(text("UPDATE subscriptions SET grace_until = now() - interval '1 second' WHERE clinic_id = :clinic"),
                       {"clinic": clinic})
            visit_version = db.scalar(text("SELECT version FROM appointments WHERE id = :id"), {"id": hold["id"]})

        denied = env.call("POST", f"/clinics/{clinic}/branches", "founder", data={
            "code": "extra", "name_ar": "فرع", "name_en": "Extra branch", "area_code": "cairo-nasr",
            "public_phone": "+20227350000", "tz": "Africa/Cairo", "address": {"street_en": "Main Street"},
        })
        assert denied.status_code == 429 and denied.json()["error"]["code"] == "subscription_limit", denied.text
        readable = env.call("GET", f"/visits/{hold['id']}", "patient_p")
        assert readable.status_code == 200 and readable.json()["status"] == "confirmed", readable.text
        slot = fetch_slots(env, branch, day)[0]
        moved = env.call("POST", branch["path"] + f"/appointments/{hold['id']}/reschedule", "patient_p", data={
            **confirm_terms_from_slot(branch, slot), "target_slot_id": slot["id"], "reason_code": "visit_rescheduled",
        }, headers={"If-Match": f'"{visit_version}"'})
        assert moved.status_code == 200, moved.text
        successor = moved.json()["receipt"]
        cancelled = env.call("POST", branch["path"] + f"/appointments/{successor['id']}/cancel", "patient_p",
                             data={"expected_policy_version": successor["policy_version"], "reason_code": "patient_change"},
                             headers={"If-Match": f'"{successor["version"]}"'})
        assert cancelled.status_code == 200, cancelled.text
        privacy = env.call("POST", "/me/privacy-requests", "patient_p", data={"kind": "export"})
        assert privacy.status_code in (201, 202), privacy.text
        assert env.call("GET", f"/me/payments/{patient_payment['id']}", "patient_p").status_code == 200
