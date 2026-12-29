"""US3, T09, T12 & T21: Temporary scoped support grants, immediate masking, revoked staff, opt-out & admin oversight."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy import text

from tests.govern_support_cases.conftest import set_session_mfa
from tests.reserve_and_move_visits.conftest import fetch_slots, terms_from_slot


def test_us3_temporary_grant_independent_mfa_and_immediate_masking_on_close_reassign_revoke(support_gov_env):
    env = support_gov_env["env"]
    branch_a1 = support_gov_env["branch_a1"]
    branch_b1 = support_gov_env["branch_b1"]

    # Create a real patient appointment in Branch A1 and link a clinic-scoped complaint to it
    slots = fetch_slots(env, branch_a1, support_gov_env["shift_day"])
    assert slots
    appt_res = env.call(
        "POST",
        branch_a1["path"] + "/appointments",
        "patient_p",
        data={**terms_from_slot(branch_a1, slots[0]), "slot_id": slots[0]["id"], "source": "online"},
        key=f"us3-appt-{uuid4().hex}",
    )
    assert appt_res.status_code == 201, appt_res.text
    appt = appt_res.json()["receipt"]

    case_res = env.call(
        "POST",
        "/support/cases",
        "patient_p",
        data={
            "clinic_id": branch_a1["clinic_id"],
            "branch_id": branch_a1["branch_id"],
            "appointment_id": appt["id"],
            "kind": "booking_issue",
            "priority": "urgent",
            "summary": "Need confirmation check on my clinic visit",
        },
        key=f"us3-case-{uuid4().hex}",
    )
    assert case_res.status_code == 201, case_res.text
    case = case_res.json()["case"]
    case_id = case["id"]

    # Platform support WITHOUT grant sees strictly masked view and is DENIED admin audit
    masked_before = env.call("GET", f"/support/cases/{case_id}", "support_op")
    assert masked_before.status_code == 200, masked_before.text
    mb = masked_before.json()
    assert mb["masked"] is True
    assert mb["active_grant"] is None
    assert mb["patient_display_name"] == "س***"
    assert mb["appointment_reference"] is None
    assert mb["replies"] == []
    assert "Need confirmation check" not in mb["summary"]

    audit_denied = env.call("GET", f"/admin/audit?ticket_id={case_id}", "support_op")
    assert audit_denied.status_code == 403

    # Platform-only ticket stays strictly metadata-only (field grant rejected 409)
    plat_case = env.call(
        "POST",
        "/support/cases",
        "patient_p",
        data={"kind": "account_help", "priority": "routine", "summary": "Platform login question"},
        key=f"us3-plat-{uuid4().hex}",
    )
    assert plat_case.status_code == 201, plat_case.text
    set_session_mfa(env, "super_admin", fresh=True)
    plat_grant = env.call(
        "POST",
        f"/support/cases/{plat_case.json()['case']['id']}/access",
        "super_admin",
        data={
            "user_id": str(env.actors["support_op"].id),
            "verbs": ["read_case_fields"],
            "fields": ["patient_display_name"],
            "reason": "Testing platform metadata-only rule",
            "ttl_minutes": 15,
        },
        key=f"us3-plat-grant-{uuid4().hex}",
    )
    assert plat_grant.status_code == 409
    assert plat_grant.json()["error"]["code"] == "platform_ticket_metadata_only"

    # Grant checks: >30 min rejected 422; stale MFA rejected 403; self-approval rejected 403
    too_long = env.call(
        "POST",
        f"/support/cases/{case_id}/access",
        "super_admin",
        data={
            "user_id": str(env.actors["support_op"].id),
            "verbs": ["read_case_fields"],
            "fields": ["patient_display_name"],
            "reason": "Too long duration",
            "ttl_minutes": 45,
        },
        key=f"us3-ttl-{uuid4().hex}",
    )
    assert too_long.status_code == 422

    set_session_mfa(env, "super_admin", fresh=False)
    no_mfa = env.call(
        "POST",
        f"/support/cases/{case_id}/access",
        "super_admin",
        data={
            "user_id": str(env.actors["support_op"].id),
            "verbs": ["read_case_fields"],
            "fields": ["patient_display_name"],
            "reason": "Missing MFA check",
            "ttl_minutes": 15,
        },
        key=f"us3-nomfa-{uuid4().hex}",
    )
    assert no_mfa.status_code == 403
    assert no_mfa.json()["error"]["code"] == "mfa_required"

    # Self-approval attempt by support_op (even with fresh MFA) -> 403
    set_session_mfa(env, "support_op", fresh=True)
    self_grant = env.call(
        "POST",
        f"/support/cases/{case_id}/access",
        "support_op",
        data={
            "user_id": str(env.actors["support_op"].id),
            "verbs": ["read_case_fields"],
            "fields": ["patient_display_name"],
            "reason": "Self-approval attempt",
            "ttl_minutes": 15,
        },
        key=f"us3-self-{uuid4().hex}",
    )
    assert self_grant.status_code == 403

    # Independent fresh-MFA approval by super_admin -> 201
    set_session_mfa(env, "super_admin", fresh=True)
    grant1 = env.call(
        "POST",
        f"/support/cases/{case_id}/access",
        "super_admin",
        data={
            "user_id": str(env.actors["support_op"].id),
            "verbs": ["read_case_fields", "read_audit_metadata"],
            "fields": ["patient_display_name", "appointment_reference"],
            "reason": "Investigate booking confirmation mismatch",
            "ttl_minutes": 20,
        },
        key=f"us3-grant1-{uuid4().hex}",
    )
    assert grant1.status_code == 201, grant1.text
    grant1_id = grant1.json()["grant"]["id"]

    # Support operator now sees ONLY granted fields and scoped audit metadata
    granted_view = env.call("GET", f"/support/cases/{case_id}", "support_op")
    assert granted_view.status_code == 200, granted_view.text
    gv = granted_view.json()
    assert gv["masked"] is False
    assert gv["active_grant"]["id"] == grant1_id
    assert gv["patient_display_name"] == "سلمى خالد"
    assert gv["appointment_reference"] == appt["public_reference"]

    audit_ok = env.call("GET", f"/admin/audit?ticket_id={case_id}", "support_op")
    assert audit_ok.status_code == 200, audit_ok.text
    assert audit_ok.json()["scoped_grant_id"] == grant1_id

    # 1) Manual revocation -> VERY NEXT read is masked immediately & audit denied
    rev = env.call(
        "POST",
        f"/support/grants/{grant1_id}/revoke",
        "super_admin",
        data={"reason": "Investigation complete"},
        key=f"us3-rev1-{uuid4().hex}",
    )
    assert rev.status_code == 200, rev.text
    after_rev = env.call("GET", f"/support/cases/{case_id}", "support_op")
    assert after_rev.status_code == 200
    assert after_rev.json()["masked"] is True
    assert after_rev.json()["active_grant"] is None
    assert after_rev.json()["appointment_reference"] is None
    assert env.call("GET", f"/admin/audit?ticket_id={case_id}", "support_op").status_code == 403

    # 2) Reissue grant, then REASSIGN ticket -> grant IMMEDIATELY revoked & next view masked!
    grant2 = env.call(
        "POST",
        f"/support/cases/{case_id}/access",
        "super_admin",
        data={
            "user_id": str(env.actors["support_op"].id),
            "verbs": ["read_case_fields"],
            "fields": ["patient_display_name"],
            "reason": "Follow-up verification",
            "ttl_minutes": 15,
        },
        key=f"us3-grant2-{uuid4().hex}",
    )
    assert grant2.status_code == 201
    assert env.call("GET", f"/support/cases/{case_id}", "support_op").json()["masked"] is False

    reassign = env.call(
        "PATCH",
        f"/support/cases/{case_id}",
        "manager_a",
        data={"assigned_to": str(env.actors["receptionist_a2"].id)},
        headers={"If-Match": f'"{case["version"]}"'},
        key=f"us3-reassign-{uuid4().hex}",
    )
    assert reassign.status_code == 200, reassign.text
    assert reassign.json()["revoked_grants"] == 1
    case = reassign.json()["case"]
    after_reassign = env.call("GET", f"/support/cases/{case_id}", "support_op")
    assert after_reassign.json()["masked"] is True
    assert after_reassign.json()["active_grant"] is None

    # 3) Reissue grant, then CLOSE ticket -> grant IMMEDIATELY revoked & cannot reopen details!
    grant3 = env.call(
        "POST",
        f"/support/cases/{case_id}/access",
        "super_admin",
        data={
            "user_id": str(env.actors["support_op"].id),
            "verbs": ["read_case_fields"],
            "fields": ["patient_display_name"],
            "reason": "Final check before close",
            "ttl_minutes": 10,
        },
        key=f"us3-grant3-{uuid4().hex}",
    )
    assert grant3.status_code == 201
    assert env.call("GET", f"/support/cases/{case_id}", "support_op").json()["masked"] is False

    closed = env.call(
        "PATCH",
        f"/support/cases/{case_id}",
        "receptionist_a2",
        data={"status": "resolved", "resolution_note": "Confirmed visit timing with clinic."},
        headers={"If-Match": f'"{case["version"]}"'},
        key=f"us3-close-{uuid4().hex}",
    )
    assert closed.status_code == 200, closed.text
    assert closed.json()["revoked_grants"] == 1
    after_close = env.call("GET", f"/support/cases/{case_id}", "support_op")
    assert after_close.json()["masked"] is True
    assert after_close.json()["active_grant"] is None

    # Cross-tenant B staff receives indistinguishable 404 on Clinic A case & alerts
    assert env.call("GET", f"/support/cases/{case_id}", "receptionist_b").status_code == 404
    assert env.call("GET", branch_a1["path"] + "/alerts", "receptionist_b").status_code == 404
    assert env.call("GET", f"/clinics/{branch_a1['clinic_id']}/audit", "owner_b").status_code == 404
    assert env.call("GET", branch_b1["path"] + "/alerts", "receptionist_a").status_code == 404


def test_t09_revoked_staff_denied_notices_and_t12_notification_suppression(support_gov_env):
    env = support_gov_env["env"]
    branch_a1 = support_gov_env["branch_a1"]

    # Create a case generating an internal alert for Branch A1
    res = env.call(
        "POST",
        branch_a1["path"] + "/handoffs",
        "receptionist_a",
        data={"kind": "handoff", "priority": "urgent", "summary": "Urgent desk escalation"},
        key=f"t09-case-{uuid4().hex}",
    )
    assert res.status_code == 201
    alerts = env.call("GET", branch_a1["path"] + "/alerts", "receptionist_a2")
    assert alerts.status_code == 200
    alert_id = alerts.json()["items"][0]["id"]

    # T09: Revoke receptionist_a2's branch grant -> very next read & old notice ack DENIED (404)
    with env.db.writer.begin() as db:
        db.execute(
            text("UPDATE user_roles SET revoked_at = clock_timestamp() WHERE user_id = :uid"),
            {"uid": env.actors["receptionist_a2"].id},
        )
    assert env.call("GET", branch_a1["path"] + "/alerts", "receptionist_a2").status_code == 404
    assert env.call(
        "POST",
        f"{branch_a1['path']}/alerts/{alert_id}/ack",
        "receptionist_a2",
        key=f"t09-ack-{uuid4().hex}",
    ).status_code == 404

    # Active staff (receptionist_a) can still acknowledge the notice cleanly
    ok_ack = env.call(
        "POST",
        f"{branch_a1['path']}/alerts/{alert_id}/ack",
        "receptionist_a",
        key=f"t09-ok-ack-{uuid4().hex}",
    )
    assert ok_ack.status_code == 200
    assert ok_ack.json()["read_at"] is not None

    # T12: Patient SMS reminder notification — withdraw consent OR cancel visit -> suppressed ('skipped')
    slots = fetch_slots(env, branch_a1, support_gov_env["shift_day"])
    appt_res = env.call(
        "POST",
        branch_a1["path"] + "/appointments",
        "patient_p",
        data={**terms_from_slot(branch_a1, slots[1]), "slot_id": slots[1]["id"], "source": "online"},
        key=f"t12-appt-{uuid4().hex}",
    )
    assert appt_res.status_code == 201, appt_res.text
    appt = appt_res.json()["receipt"]

    # Seed an SMS reminder notification for this visit & patient
    with env.db.writer.begin() as db:
        notif_optout_id = db.scalar(
            text(
                "INSERT INTO notifications (clinic_id, branch_id, user_id, appointment_id, channel, template, dedupe_key, status) "
                "VALUES (:c, :b, :u, :a, 'sms', 'visit.reminder', :dk, 'failed') RETURNING id"
            ),
            {
                "c": branch_a1["clinic_id"],
                "b": branch_a1["branch_id"],
                "u": env.actors["patient_p"].id,
                "a": appt["id"],
                "dk": f"t12-optout-{uuid4().hex}",
            },
        )
        notif_exhaust_id = db.scalar(
            text(
                "INSERT INTO notifications (clinic_id, branch_id, user_id, channel, template, dedupe_key, status, attempts) "
                "VALUES (:c, :b, :u, 'in_app', 'support.retry_test', :dk, 'failed', 2) RETURNING id"
            ),
            {
                "c": branch_a1["clinic_id"],
                "b": branch_a1["branch_id"],
                "u": env.actors["receptionist_a"].id,
                "dk": f"t12-exhaust-{uuid4().hex}",
            },
        )

    # Patient opts out of reminders via Feature 011 privacy API
    optout = env.call(
        "POST",
        "/me/consents",
        "patient_p",
        data={"purpose": "reminders", "decision": "withdrawn", "policy_version": "2026-12-v1"},
        key=f"t12-consent-{uuid4().hex}",
    )
    assert optout.status_code in (200, 201), optout.text

    # Retrying SMS reminder suppresses delivery ('skipped', 'recipient_opted_out') while keeping confirmed visit intact!
    suppressed = env.call(
        "POST",
        f"/support/notifications/{notif_optout_id}/retry",
        "manager_a",
        data={"provider_outcome": "delivered", "provider_ref": "SMS-999"},
    )
    assert suppressed.status_code == 200, suppressed.text
    assert suppressed.json()["status"] == "skipped"
    assert suppressed.json()["error_code"] == "recipient_opted_out"

    # 3rd failed attempt flags notification as 'exhausted'
    exhausted = env.call(
        "POST",
        f"/support/notifications/{notif_exhaust_id}/retry",
        "manager_a",
        data={"provider_outcome": "failed", "error_code": "gateway_timeout"},
    )
    assert exhausted.status_code == 200, exhausted.text
    assert exhausted.json()["status"] == "exhausted"
    assert exhausted.json()["attempts"] == 3


def test_t21_minimum_pilot_admin_oversight_flags_health_users_and_clinic_activity(support_gov_env):
    env = support_gov_env["env"]
    branch_a1 = support_gov_env["branch_a1"]

    # R06 sanitized branch activity (manager allowed, receptionist denied 403)
    assert env.call("GET", f"/clinics/{branch_a1['clinic_id']}/audit", "receptionist_a").status_code == 403
    clinic_audit = env.call("GET", f"/clinics/{branch_a1['clinic_id']}/audit?branch_id={branch_a1['branch_id']}", "manager_a")
    assert clinic_audit.status_code == 200, clinic_audit.text
    assert isinstance(clinic_audit.json()["items"], list)

    # A01 masked aggregate pilot overview (ZERO patient rows, names or prompts!)
    assert env.call("GET", "/admin/overview", "support_op").status_code == 403
    ov = env.call("GET", "/admin/overview", "super_admin")
    assert ov.status_code == 200, ov.text
    ov_text = ov.text
    assert ov.json()["masked"] is True
    assert "aggregates" in ov.json()
    assert "سلمى خالد" not in ov_text
    assert "أحمد سامي" not in ov_text

    # A11 health distinguishes AI outage (degraded) from booking authority (operational)
    health = env.call("GET", "/admin/health", "support_op")
    assert health.status_code == 200, health.text
    comps = health.json()["components"]
    assert comps["booking_authority"]["status"] == "operational"
    assert comps["ai_assistant"]["status"] == "degraded"
    assert any(inc["code"] == "ai_assistant_unavailable" and inc["booking_impacted"] is False for inc in health.json()["incidents"])

    # A10 controlled feature flags: self-approval denied (403), secret rejected (422), platform kill switch wins (409)
    set_session_mfa(env, "super_admin", fresh=True)
    self_flag = env.call(
        "PUT",
        "/admin/settings/flags",
        "super_admin",
        data={
            "key": "pilot.ai_assistant",
            "enabled": False,
            "requested_by": str(env.actors["super_admin"].id),
            "reason": "Self-approval attempt",
        },
        key=f"flag-self-{uuid4().hex}",
    )
    assert self_flag.status_code == 403
    assert self_flag.json()["error"]["code"] == "self_approval_forbidden"

    secret_flag = env.call(
        "PUT",
        "/admin/settings/flags",
        "super_admin",
        data={
            "key": "pilot.ai_assistant",
            "enabled": False,
            "audience": {"api_key": "should-never-be-stored"},
            "reason": "Testing secret field rejection",
        },
        key=f"flag-secret-{uuid4().hex}",
    )
    assert secret_flag.status_code == 422

    # Independent approval by super_admin for request from super_admin_2 disables global kill switch
    kill_switch = env.call(
        "PUT",
        "/admin/settings/flags",
        "super_admin",
        data={
            "key": "pilot.ai_assistant",
            "enabled": False,
            "requested_by": str(env.actors["super_admin_2"].id),
            "reason": "Keep AI assistant off for manual pilot",
        },
        key=f"flag-global-{uuid4().hex}",
    )
    assert kill_switch.status_code == 200, kill_switch.text

    # Trying to enable clinic-scoped flag while platform kill switch is OFF -> 409 platform_kill_switch_active
    clinic_override = env.call(
        "PUT",
        "/admin/settings/flags",
        "super_admin",
        data={
            "clinic_id": branch_a1["clinic_id"],
            "key": "pilot.ai_assistant",
            "enabled": True,
            "requested_by": str(env.actors["super_admin_2"].id),
            "reason": "Attempt clinic override against kill switch",
        },
        key=f"flag-override-{uuid4().hex}",
    )
    assert clinic_override.status_code == 409
    assert clinic_override.json()["error"]["code"] == "platform_kill_switch_active"

    # A04 masked accounts summary (zero password_hash / credentials)
    users = env.call("GET", "/admin/users", "super_admin")
    assert users.status_code == 200, users.text
    assert len(users.json()["items"]) >= 3
    assert "password_hash" not in users.text
    assert all("***" in (u["masked_name"] or "***") for u in users.json()["items"])
