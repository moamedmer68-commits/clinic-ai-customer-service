"""T014 tests: automatic outbox leasing/consumption, inbox deduplication, and scoped stream cursors."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from clinic_platform.identity.sessions import IdentityError
from clinic_platform.messaging.worker import QueueEventWorker, SimulatedDelivery
from tests.deliver_queue_updates.conftest import migrate
from tests.deliver_queue_updates.test_live_queue import booked_patient, check_in
from tests.reserve_and_move_visits.conftest import _seed_patient, fetch_slots


def test_outbox_worker_races_matches_released_slot_suppresses_reminders_and_dedups_replay(monkeypatch, request):
    monkeypatch.setenv("PRIVACY_RIGHTS_ENABLED", "true")
    env, scope, day = request.getfixturevalue("queue_env")
    _seed_patient(env, "wait_auto_next", "Synthetic Auto Next")
    slots = fetch_slots(env, scope, day)
    slot = slots[0]
    branch_path = scope["path"]

    # Book patient_p into slot[0] and queue a verified reminder for them.
    appt = booked_patient(env, scope, slot, "patient_p")
    assert env.call(
        "POST", "/me/consents", "patient_p", data={"purpose": "reminders", "decision": "granted"},
    ).status_code in (200, 201)
    with env.db.writer.begin() as db:
        db.execute(text("""
            INSERT INTO notification_preferences
                (user_id, purpose, channel, enabled, locale, endpoint_ref, verified_at)
            VALUES (:patient, 'reminders', 'email', true, 'en-EG', 'synthetic-auto-email', clock_timestamp())
        """), {"patient": env.actors["patient_p"].id})
        db.execute(text("""
            INSERT INTO notifications(clinic_id, branch_id, user_id, appointment_id, channel, template,
                dedupe_key, status, queue_purpose, queue_revision)
            VALUES (:clinic, :branch, :user_id, :appt_id, 'email', 'visit_reminder',
                :dedupe, 'queued', 'reminders', 1)
        """), {
            "clinic": scope["clinic"], "branch": scope["branch"],
            "user_id": env.actors["patient_p"].id, "appt_id": appt["id"],
            "dedupe": f"auto-rem:{appt['id']}",
        })

    # Enroll wait_auto_next in waitlist covering slot[0].
    starts = datetime.fromisoformat(slot["starts_at"])
    enroll = env.call(
        "POST", branch_path + "/waitlist", "wait_auto_next",
        data={
            "service_id": scope["service"],
            "earliest": (starts - timedelta(hours=1)).isoformat(),
            "latest": (starts + timedelta(hours=2)).isoformat(),
        },
        headers={"Idempotency-Key": "auto-wait-001"},
    )
    assert enroll.status_code == 201, enroll.text

    # Cancel appointment -> Feature 009 writes appointment.cancelled outbox event.
    cancelled = env.call(
        "POST", f"{branch_path}/appointments/{appt['id']}/cancel", "receptionist_a",
        data={"expected_policy_version": appt["policy_version"], "reason_code": "patient_change"},
        headers={"If-Match": '"1"'},
    )
    assert cancelled.status_code == 200, cancelled.text

    with env.db.writer.begin() as db:
        cancel_event_id = db.scalar(text("""
            SELECT id FROM outbox_events
            WHERE kind = 'appointment.cancelled' AND aggregate_id = :appt
        """), {"appt": appt["id"]})
    assert cancel_event_id is not None

    # Race 4 concurrent workers using the restricted runtime role.
    workers = [QueueEventWorker(engine=env.db.runtime, worker_id=uuid4()) for _ in range(4)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        batches = list(pool.map(
            lambda pair: pair[1].process_batch(limit=10, request_id=f"req-race-{pair[0]}"),
            enumerate(workers),
        ))
    completed = [item for batch in batches for item in batch if item.get("event_id") == str(cancel_event_id)]
    assert len(completed) == 1
    assert completed[0]["status"] == "published"
    assert completed[0]["replayed"] is False
    assert completed[0]["outcome"] == {
        "action": "waitlist_match",
        "match_outcome": "offered",
        "suppressed_reminders": 1,
    }

    # Verify waitlist entry received offer and cancelled appointment reminder was suppressed.
    wait_view = env.call("GET", branch_path + "/waitlist", "wait_auto_next")
    assert wait_view.status_code == 200 and wait_view.json()["items"][0]["status"] == "offered"
    with env.db.writer.begin() as db:
        rem_status = db.scalar(text("SELECT status FROM notifications WHERE dedupe_key = :d"),
                               {"d": f"auto-rem:{appt['id']}"})
    assert rem_status == "skipped"

    # Patient cannot replay branch outbox (403); staff can replay -> inbox_events deduplicates cleanly.
    assert env.call("POST", f"{branch_path}/queue-outbox/{cancel_event_id}/replay", "patient_p").status_code == 403
    requeued = env.call("POST", f"{branch_path}/queue-outbox/{cancel_event_id}/replay", "receptionist_a")
    assert requeued.status_code == 202, requeued.text
    assert requeued.json()["status"] == "ready"

    replay_results = workers[0].process_batch(limit=10, request_id="req-replay-1")
    assert len(replay_results) == 1
    assert replay_results[0]["event_id"] == str(cancel_event_id)
    assert replay_results[0]["replayed"] is True
    assert replay_results[0]["outcome"]["match_outcome"] == "offered"

    # Guarded downgrade refuses execution while inbox_events contains records.
    with pytest.raises(RuntimeError, match="Preserve Feature 015"):
        migrate(env.db, "downgrade", "012_ground_clinic_reception")


def test_outbox_expired_lease_recovery_dead_letter_and_inbox_deduplication(monkeypatch, request):
    monkeypatch.setenv("PRIVACY_RIGHTS_ENABLED", "true")
    env, scope, day = request.getfixturevalue("queue_env")
    slots = fetch_slots(env, scope, day)
    appt = booked_patient(env, scope, slots[0], "patient_p")
    clinic_id = UUID(scope["clinic"])
    branch_id = UUID(scope["branch"])

    # Worker 1 leases the appointment.confirmed outbox event, then its lease expires.
    worker_1 = QueueEventWorker(engine=env.db.runtime, worker_id=uuid4(), lease_seconds=10)
    worker_2 = QueueEventWorker(engine=env.db.runtime, worker_id=uuid4(), lease_seconds=10)
    leased = worker_1.lease_outbox(limit=5, request_id="req-lease-1")
    assert len(leased) >= 1
    event_id = UUID(leased[0]["id"])
    assert leased[0]["attempts"] == 1

    # Stale worker cannot fail/complete after another worker recovers an expired lease.
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE outbox_events SET lease_until = clock_timestamp() - interval '1 second' WHERE id = :id"),
                   {"id": event_id})
    recovered = worker_2.lease_outbox(limit=5, request_id="req-lease-2")
    assert any(item["id"] == str(event_id) and item["attempts"] == 2 for item in recovered)
    with pytest.raises(IdentityError) as stale_err:
        worker_1.complete_event(event_id, request_id="req-stale-1")
    assert stale_err.value.code == "conflict"

    # Bounded failure: failing attempt 2 re-queues; failing attempt 3 dead-letters.
    failed_2 = worker_2.fail_event(event_id, request_id="req-fail-2")
    assert failed_2["status"] == "ready" and failed_2["attempts"] == 2
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE outbox_events SET available_at = clock_timestamp() WHERE id = :id"), {"id": event_id})
    leased_3 = worker_2.lease_outbox(limit=5, request_id="req-lease-3")
    assert any(item["id"] == str(event_id) and item["attempts"] == 3 for item in leased_3)
    failed_3 = worker_2.fail_event(event_id, request_id="req-fail-3")
    assert failed_3["status"] == "dead" and failed_3["attempts"] == 3

    # Inbox deduplication and digest mismatch rejection for simulated delivery outcomes.
    assert env.call(
        "POST", "/me/consents", "patient_p", data={"purpose": "reminders", "decision": "granted"},
    ).status_code in (200, 201)
    with env.db.writer.begin() as db:
        db.execute(text("""
            INSERT INTO notification_preferences
                (user_id, purpose, channel, enabled, locale, endpoint_ref, verified_at)
            VALUES (:patient, 'reminders', 'sms', true, 'en-EG', 'synthetic-inbox-sms', clock_timestamp())
        """), {"patient": env.actors["patient_p"].id})
        notice_id = db.scalar(text("""
            INSERT INTO notifications(clinic_id, branch_id, user_id, appointment_id, channel, template,
                dedupe_key, status, queue_purpose, queue_revision)
            VALUES (:clinic, :branch, :user_id, :appt_id, 'sms', 'visit_reminder',
                :dedupe, 'queued', 'reminders', 1)
            RETURNING id
        """), {
            "clinic": scope["clinic"], "branch": scope["branch"],
            "user_id": env.actors["patient_p"].id, "appt_id": appt["id"],
            "dedupe": f"inbox-sms:{appt['id']}",
        })

    worker_sim = QueueEventWorker(engine=env.db.runtime, delivery=SimulatedDelivery("delivered"))
    payload = {"notice_id": str(notice_id), "outcome": "delivered", "schema": 1}
    first = worker_sim.ingest_simulated_outcome(
        clinic_id=clinic_id, branch_id=branch_id, source="simulated_delivery",
        event_key="sim-evt-001", payload=payload, notice_id=notice_id, request_id="req-in-1",
    )
    assert first["replayed"] is False and first["status"] == "processed"
    assert first["outcome"]["status"] == "delivered" and first["outcome"]["attempts"] == 1
    assert "synthetic-inbox-sms" not in str(first)

    # Identical replay returns preserved outcome without incrementing attempts.
    replay = worker_sim.ingest_simulated_outcome(
        clinic_id=clinic_id, branch_id=branch_id, source="simulated_delivery",
        event_key="sim-evt-001", payload=payload, notice_id=notice_id, request_id="req-in-2",
    )
    assert replay["replayed"] is True and replay["outcome"]["attempts"] == 1

    # Altered payload digest for same (source, event_key) is rejected with conflict.
    with pytest.raises(IdentityError) as mismatch:
        worker_sim.ingest_simulated_outcome(
            clinic_id=clinic_id, branch_id=branch_id, source="simulated_delivery",
            event_key="sim-evt-001", payload={**payload, "tampered": True}, notice_id=notice_id,
            request_id="req-in-3",
        )
    assert mismatch.value.code == "conflict"

    # Unknown source or schema revision rejected cleanly.
    with pytest.raises(IdentityError) as bad_source:
        worker_sim.ingest_simulated_outcome(
            clinic_id=clinic_id, branch_id=branch_id, source="untrusted_vendor",
            event_key="sim-evt-002", payload=payload, notice_id=notice_id, request_id="req-in-4",
        )
    assert bad_source.value.code == "validation_error"


def test_scoped_queue_stream_cursor_deltas_gap_reload_and_foreign_scope_denial(queue_env):
    env, scope, day = queue_env
    _seed_patient(env, "stream_other", "Synthetic Stream Other")
    slots = fetch_slots(env, scope, day)
    first = booked_patient(env, scope, slots[0], "stream_other")
    second = booked_patient(env, scope, slots[1], "patient_p")
    turn_1 = check_in(env, scope["path"], first)
    turn_2 = check_in(env, scope["path"], second)

    with env.db.writer.begin() as db:
        db.execute(text("UPDATE queue_entries SET local_day = (clock_timestamp() AT TIME ZONE 'Africa/Cairo')::date"))
        db.execute(text("UPDATE queue_stream_events SET local_day = (clock_timestamp() AT TIME ZONE 'Africa/Cairo')::date"))

    staff_path = scope["path"] + "/queue/events"
    snap = env.call("GET", staff_path, "receptionist_a")
    assert snap.status_code == 200, snap.text
    snap_body = snap.json()
    assert snap_body["mode"] == "snapshot"
    assert isinstance(snap_body["cursor"], str) and len(snap_body["cursor"]) >= 8
    assert [i["number"] for i in snap_body["items"]] == [1, 2]

    # Caught-up delta poll returns empty items.
    caught_up = env.call("GET", f"{staff_path}?cursor={snap_body['cursor']}", "receptionist_a")
    assert caught_up.status_code == 200, caught_up.text
    assert caught_up.json()["mode"] == "delta"
    assert caught_up.json()["items"] == []

    # Advance turn_2 -> delta returns only turn_2 without peer names.
    called = env.call(
        "POST", f"{scope['path']}/queue/{turn_2['id']}/call", "receptionist_a",
        data={"action": "call"}, headers={"If-Match": f'"{turn_2["version"]}"'},
    )
    assert called.status_code == 200, called.text
    delta = env.call("GET", f"{staff_path}?cursor={snap_body['cursor']}", "receptionist_a")
    assert delta.status_code == 200, delta.text
    assert delta.json()["mode"] == "delta"
    assert [i["number"] for i in delta.json()["items"]] == [2]
    assert delta.json()["items"][0]["status"] == "called"
    assert "Synthetic Stream Other" not in delta.text

    # Malformed cursor rejected 422; forged foreign-branch cursor rejected 404.
    assert env.call("GET", f"{staff_path}?cursor=not!valid", "receptionist_a").status_code == 422
    import base64, json
    foreign_payload = json.dumps({
        "c": str(uuid4()), "b": str(uuid4()), "d": "2026-12-30", "s": 0,
    }).encode("utf-8")
    foreign_cursor = base64.urlsafe_b64encode(foreign_payload).decode("ascii").rstrip("=")
    assert env.call("GET", f"{staff_path}?cursor={foreign_cursor}", "receptionist_a").status_code == 404

    # Add a subsequent delay update and prune earlier stream rows so min_seq > snap_seq + 1 -> snapshot_reload.
    delayed = env.call(
        "POST", f"{scope['path']}/queue/{turn_2['id']}/call", "receptionist_a",
        data={"action": "delay", "delay_minutes": 10}, headers={"If-Match": f'"{called.json()["entry"]["version"]}"'},
    )
    assert delayed.status_code == 200, delayed.text
    with env.db.writer.begin() as db:
        max_seq = db.scalar(text("SELECT max(seq) FROM queue_stream_events"))
        db.execute(text("DELETE FROM queue_stream_events WHERE seq < :m"), {"m": max_seq})

    reloaded = env.call("GET", f"{staff_path}?cursor={snap_body['cursor']}", "receptionist_a")
    assert reloaded.status_code == 200, reloaded.text
    assert reloaded.json()["mode"] == "snapshot_reload"
    assert [i["number"] for i in reloaded.json()["items"]] == [1, 2]
    assert turn_1["id"] in {i["id"] for i in reloaded.json()["items"]}
