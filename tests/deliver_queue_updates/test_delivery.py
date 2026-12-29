"""Consent withdrawal, quiet hours, cancellation, bounded retries, and credential expiry."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text

from clinic_platform.messaging.worker import SimulatedDelivery
from tests.deliver_queue_updates.test_live_queue import booked_patient, check_in
from tests.reserve_and_move_visits.conftest import fetch_slots


def test_uncertain_delay_delivery_and_withdrawal(monkeypatch, request):
    monkeypatch.setenv("PRIVACY_RIGHTS_ENABLED", "true")
    monkeypatch.setenv("SUPPORT_GOVERNANCE_ENABLED", "true")
    env, scope, day = request.getfixturevalue("queue_env")
    appointment = booked_patient(env, scope, fetch_slots(env, scope, day)[0], "patient_p")
    branch_path = scope["path"]
    turn = check_in(env, branch_path, appointment)
    delay = env.call(
        "POST", f"{branch_path}/queue/{turn['id']}/call", "receptionist_a",
        data={"action": "delay", "delay_minutes": 15}, headers={"If-Match": f'"{turn["version"]}"'},
    )
    assert delay.status_code == 200, delay.text
    turn = delay.json()["entry"]

    granted = env.call(
        "POST", "/me/consents", "patient_p", data={"purpose": "clinic_updates", "decision": "granted"},
    )
    assert granted.status_code in (200, 201), granted.text
    with env.db.writer.begin() as db:
        db.execute(text("""
            INSERT INTO notification_preferences
                (user_id, purpose, channel, enabled, locale, endpoint_ref, verified_at)
            VALUES (:patient, 'clinic_updates', 'sms', true, 'en-EG', 'synthetic-sms-delay', clock_timestamp()),
                   (:patient, 'clinic_updates', 'email', true, 'en-EG', 'synthetic-email-delay', clock_timestamp())
        """), {"patient": env.actors["patient_p"].id})

    notice = env.call(
        "POST", branch_path + "/delay-notices", "receptionist_a",
        data={"queue_id": turn["id"]}, headers={"If-Match": f'"{turn["version"]}"'},
    )
    assert notice.status_code == 202, notice.text
    assert notice.json()["eligible_count"] == 1
    delivery_path = branch_path + "/queue-notifications"
    queued = env.call("GET", delivery_path, "receptionist_a")
    assert queued.status_code == 200, queued.text
    channels = {item["channel"]: item for item in queued.json()["items"]}
    assert set(channels) == {"sms", "email"}
    assert {item["status"] for item in channels.values()} == {"queued"}

    inbox = env.call("GET", "/me/notifications", "patient_p")
    assert inbox.status_code == 200, inbox.text
    [saved] = inbox.json()["items"]
    assert saved["channel"] == "in_app" and saved["read_at"] is None
    marked = env.call(
        "POST", f"/me/notifications/{saved['id']}/read", "patient_p",
        headers={"If-Match": f'"{saved["version"]}"'},
    )
    assert marked.status_code == 200, marked.text
    assert marked.json()["read_at"] is not None

    env.app.state.queue_updates.delivery = SimulatedDelivery("uncertain")
    sms_id = channels["sms"]["id"]
    uncertain = env.call("POST", f"{delivery_path}/{sms_id}/simulate", "receptionist_a")
    assert uncertain.status_code == 200, uncertain.text
    assert (uncertain.json()["status"], uncertain.json()["attempts"], uncertain.json()["reason"]) == (
        "failed", 1, "ack_unknown",
    )
    wrong_owner = env.call("POST", f"/support/notifications/{sms_id}/retry", "manager_a",
                           data={"provider_outcome": "delivered", "provider_ref": "synthetic-ref"})
    assert wrong_owner.status_code == 404, wrong_owner.text

    withdrawn = env.call(
        "POST", "/me/consents", "patient_p", data={"purpose": "clinic_updates", "decision": "withdrawn"},
    )
    assert withdrawn.status_code in (200, 201), withdrawn.text
    # Advance the scheduled retry in the disposable schema, without a real-time sleep.
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE notifications SET deliver_at = clock_timestamp() WHERE id = :notice"), {"notice": sms_id})

    env.app.state.queue_updates.delivery = SimulatedDelivery("delivered")
    for _ in range(2):
        no_repeat = env.call("POST", f"{delivery_path}/{sms_id}/simulate", "receptionist_a")
        assert no_repeat.status_code == 200, no_repeat.text
        assert (no_repeat.json()["status"], no_repeat.json()["attempts"], no_repeat.json()["reason"]) == (
            "exhausted", 1, "unconfirmed_delivery",
        )
    never_sent = env.call("POST", f"{delivery_path}/{channels['email']['id']}/simulate", "receptionist_a")
    assert never_sent.status_code == 200, never_sent.text
    assert (never_sent.json()["status"], never_sent.json()["attempts"]) == ("skipped", 0)

    desk = env.call("GET", delivery_path, "receptionist_a")
    assert desk.status_code == 200, desk.text
    assert {item["channel"]: item["status"] for item in desk.json()["items"]} == {"sms": "exhausted", "email": "skipped"}
    assert "synthetic-sms-delay" not in desk.text and "synthetic-email-delay" not in desk.text


def test_quiet_hours_reconcile_bounded_retries_and_cancelled_visit_suppression(monkeypatch, request):
    monkeypatch.setenv("PRIVACY_RIGHTS_ENABLED", "true")
    env, scope, day = request.getfixturevalue("queue_env")
    branch_path = scope["path"]
    delivery_path = branch_path + "/queue-notifications"
    slots = fetch_slots(env, scope, day)

    # Unverified channel cannot be enabled via preference API (409).
    unverified_attempt = env.call(
        "PUT", "/me/notification-preferences", "patient_p",
        data={"purpose": "reminders", "channel": "sms", "enabled": True, "locale": "ar-EG"},
        headers={"If-Match": '"0"'},
    )
    assert unverified_attempt.status_code == 409

    # Grant reminders consent and seed verified SMS, email, and web_push channels.
    assert env.call(
        "POST", "/me/consents", "patient_p", data={"purpose": "reminders", "decision": "granted"},
    ).status_code in (200, 201)
    with env.db.writer.begin() as db:
        db.execute(text("""
            INSERT INTO notification_preferences
                (user_id, purpose, channel, enabled, locale, endpoint_ref, verified_at)
            VALUES (:patient, 'reminders', 'sms', true, 'ar-EG', 'synthetic-sms-rem', clock_timestamp()),
                   (:patient, 'reminders', 'email', true, 'en-EG', 'synthetic-email-rem', clock_timestamp()),
                   (:patient, 'reminders', 'web_push', true, 'en-EG', 'synthetic-push-rem', clock_timestamp())
        """), {"patient": env.actors["patient_p"].id})

    # Configure quiet hours on SMS covering current Cairo local time via API with If-Match.
    now_cairo = datetime.now(ZoneInfo("Africa/Cairo"))
    quiet_start = (now_cairo - timedelta(minutes=30)).strftime("%H:%M")
    quiet_end = (now_cairo + timedelta(minutes=90)).strftime("%H:%M")
    updated = env.call(
        "PUT", "/me/notification-preferences", "patient_p",
        data={"purpose": "reminders", "channel": "sms", "enabled": True, "locale": "ar-EG",
              "quiet_start": quiet_start, "quiet_end": quiet_end},
        headers={"If-Match": '"1"'},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["quiet_hours"] is not None
    assert env.call(
        "PUT", "/me/notification-preferences", "patient_p",
        data={"purpose": "reminders", "channel": "sms", "enabled": False, "locale": "ar-EG"},
        headers={"If-Match": '"1"'},
    ).status_code == 412

    # Ensure both appointments sit inside the next 24h reminder window without disturbing slot spacing.
    appt_live = booked_patient(env, scope, slots[0], "patient_p")
    appt_cancel = booked_patient(env, scope, slots[1], "patient_p")
    with env.db.writer.begin() as db:
        db.execute(text("""
            WITH shift AS (
                SELECT min(starts_at) - (clock_timestamp() + interval '4 hours') AS delta
                FROM appointments WHERE id IN (:a1, :a2)
            )
            UPDATE appointments a
            SET busy_from = a.busy_from - shift.delta,
                starts_at = a.starts_at - shift.delta,
                ends_at = a.ends_at - shift.delta,
                busy_until = a.busy_until - shift.delta
            FROM shift
            WHERE a.id IN (:a1, :a2)
        """), {"a1": appt_live["id"], "a2": appt_cancel["id"]})

    prepared = env.call("POST", branch_path + "/queue-reminders", "receptionist_a")
    assert prepared.status_code == 202, prepared.text
    assert prepared.json()["queued_count"] >= 6

    all_notices = env.call("GET", delivery_path, "receptionist_a").json()["items"]
    with env.db.writer.begin() as db:
        rows = db.execute(text("""
            SELECT id, appointment_id, channel FROM notifications
            WHERE queue_purpose = 'reminders' AND channel IN ('sms', 'email', 'web_push')
        """)).all()
    by_appt_channel = {(str(a), ch): str(nid) for nid, a, ch in rows}
    assert len(all_notices) >= 6

    # 1. Quiet hours defers SMS deliver_at without incrementing attempts.
    sms_live = by_appt_channel[(appt_live["id"], "sms")]
    env.app.state.queue_updates.delivery = SimulatedDelivery("delivered")
    deferred = env.call("POST", f"{delivery_path}/{sms_live}/simulate", "receptionist_a")
    assert deferred.status_code == 200, deferred.text
    assert deferred.json()["status"] == "queued" and deferred.json()["attempts"] == 0

    # 2. Uncertain acknowledgment reconciled as delivered with attempts still 1 (no resend).
    push_live = by_appt_channel[(appt_live["id"], "web_push")]
    env.app.state.queue_updates.delivery = SimulatedDelivery("uncertain")
    first_try = env.call("POST", f"{delivery_path}/{push_live}/simulate", "receptionist_a")
    assert (first_try.json()["status"], first_try.json()["attempts"], first_try.json()["reason"]) == (
        "failed", 1, "ack_unknown"
    )
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE notifications SET deliver_at = clock_timestamp() WHERE id = :id"), {"id": push_live})
    env.app.state.queue_updates.delivery = SimulatedDelivery("reconciled")
    reconciled = env.call("POST", f"{delivery_path}/{push_live}/simulate", "receptionist_a")
    assert (reconciled.json()["status"], reconciled.json()["attempts"], reconciled.json()["reason"]) == (
        "delivered", 1, None
    )

    # 3. Bounded retries: 3 rejections exhaust the notice and surface it to authorized staff.
    email_live = by_appt_channel[(appt_live["id"], "email")]
    env.app.state.queue_updates.delivery = SimulatedDelivery("rejected")
    for expected_attempt, expected_status in ((1, "failed"), (2, "failed"), (3, "exhausted")):
        with env.db.writer.begin() as db:
            db.execute(text("UPDATE notifications SET deliver_at = clock_timestamp() WHERE id = :id"), {"id": email_live})
        res = env.call("POST", f"{delivery_path}/{email_live}/simulate", "receptionist_a")
        assert (res.json()["status"], res.json()["attempts"], res.json()["reason"]) == (
            expected_status, expected_attempt, "simulated_rejection"
        )
    # 4th call never retries past exhaustion.
    still_exhausted = env.call("POST", f"{delivery_path}/{email_live}/simulate", "receptionist_a")
    assert still_exhausted.json()["status"] == "exhausted" and still_exhausted.json()["attempts"] == 3

    # 4. Cancelled visit suppresses queued reminder without sending.
    assert env.call(
        "POST", f"{branch_path}/appointments/{appt_cancel['id']}/cancel", "receptionist_a",
        data={"expected_policy_version": appt_cancel["policy_version"], "reason_code": "patient_change"},
        headers={"If-Match": '"1"'},
    ).status_code == 200
    email_cancel = by_appt_channel[(appt_cancel["id"], "email")]
    env.app.state.queue_updates.delivery = SimulatedDelivery("delivered")
    suppressed = env.call("POST", f"{delivery_path}/{email_cancel}/simulate", "receptionist_a")
    assert (suppressed.json()["status"], suppressed.json()["attempts"], suppressed.json()["reason"]) == (
        "skipped", 0, "authorization_or_visit_changed"
    )


def test_credential_expiry_reminder_and_independent_unpublishing_and_revoked_staff(queue_env):
    env, scope, _ = queue_env
    branch_path = scope["path"]
    delivery_path = branch_path + "/queue-notifications"

    # Set an active approved doctor verification to expire in 10 days -> staff receives credential_expiry notice.
    with env.db.writer.begin() as db:
        doc_ver_id = db.scalar(text("""
            SELECT v.id FROM verifications v
            WHERE v.doctor_id = :doc AND v.status = 'approved'
            ORDER BY v.submitted_at DESC LIMIT 1
        """), {"doc": scope["doctor_id"]})
        assert doc_ver_id is not None
        db.execute(text("""
            UPDATE verifications SET expires_at = clock_timestamp() + interval '10 days'
            WHERE id = :vid
        """), {"vid": doc_ver_id})

    first_run = env.call("POST", branch_path + "/queue-reminders", "receptionist_a")
    assert first_run.status_code == 202, first_run.text
    assert first_run.json()["credential_notice_count"] >= 1
    # Replay deduplicates the same credential expiry notice revision.
    second_run = env.call("POST", branch_path + "/queue-reminders", "receptionist_a")
    assert second_run.status_code == 202 and second_run.json()["credential_notice_count"] == 0

    staff_notices = env.call("GET", delivery_path, "receptionist_a").json()["items"]
    assert any(item["template"] == "credential_expiry" and item["purpose"] == "credentials" for item in staff_notices)

    # FR-007: When the credential expires, public directory preview unpublishes the doctor
    # even if no reminder was ever sent or all notifications failed.
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE notifications SET status = 'exhausted' WHERE template = 'credential_expiry'"))
        db.execute(text("""
            UPDATE verifications SET expires_at = clock_timestamp() - interval '1 minute'
            WHERE id = :vid
        """), {"vid": doc_ver_id})
        preview = db.scalar(
            text("SELECT directory_public_preview(:clinic, 'en-EG', clock_timestamp())"),
            {"clinic": scope["clinic"]},
        )
    published_doctors = [
        doc["doctor_id"]
        for br in (preview or {}).get("branches", [])
        for doc in br.get("doctors", [])
    ]
    assert scope["doctor_id"] not in published_doctors

    # Revoked staff immediately loses access to branch delivery & reminder routes.
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE user_roles SET revoked_at = clock_timestamp() WHERE user_id = :actor"),
                   {"actor": env.actors["receptionist_a"].id})
    assert env.call("GET", delivery_path, "receptionist_a").status_code == 404
    assert env.call("POST", branch_path + "/queue-reminders", "receptionist_a").status_code == 404
