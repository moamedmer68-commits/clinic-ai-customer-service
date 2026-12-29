"""PostgreSQL 16 integration tests for Feature 010 direct P13 support intake (013 fixture boundary & AI-offline T10)."""

from tests.reserve_and_move_visits.conftest import fetch_slots, terms_from_slot


def test_p13_direct_support_ticket_lifecycle_idempotency_and_ai_offline(patient_portal_env):
    env, branches, day1, _ = patient_portal_env
    alpha = branches[0]
    slots = fetch_slots(env, alpha, day1)

    # Confirm AI graph is offline (T10 — GEMINI_API_KEY unset).
    assert env.app.state.graph is None

    booked = env.call("POST", alpha["path"] + "/appointments", "patient_a",
                      data=terms_from_slot(alpha, slots[0]), headers={"Idempotency-Key": "help-book-1"})
    assert booked.status_code == 201
    appt = booked.json()["receipt"]

    # Create a direct support ticket linked to Patient A's own visit (ar-EG).
    create = env.call(
        "POST",
        "/tickets",
        "patient_a",
        data={
            "kind": "booking_issue",
            "summary": "محتاج أتأكد من تفاصيل الوصول للفرع قبل الموعد.",
            "appointment_id": appt["id"],
        },
        headers={"Idempotency-Key": "ticket-create-1", "Accept-Language": "ar-EG"},
    )
    assert create.status_code == 201, create.text
    ticket = create.json()["ticket"]
    assert ticket["public_reference"].startswith("HD-")
    assert ticket["status"] == "acknowledged"
    assert ticket["awaiting_human_response"] is True
    assert ticket["appointment_reference"] == appt["public_reference"]
    assert len(ticket["replies"]) == 1
    assert ticket["replies"][0]["author_role"] == "system"
    assert "تأكيد استلام آلي" in ticket["replies"][0]["body"]
    etag_v1 = create.headers["ETag"]
    assert etag_v1 == '"1"'

    # Idempotent replay returns identical ticket without creating a second ticket; payload mismatch returns 409.
    replay = env.call(
        "POST",
        "/tickets",
        "patient_a",
        data={
            "kind": "booking_issue",
            "summary": "محتاج أتأكد من تفاصيل الوصول للفرع قبل الموعد.",
            "appointment_id": appt["id"],
        },
        headers={"Idempotency-Key": "ticket-create-1", "Accept-Language": "ar-EG"},
    )
    assert replay.status_code == 200
    assert replay.json()["replayed"] is True
    assert replay.json()["ticket"]["id"] == ticket["id"]

    mismatch = env.call(
        "POST",
        "/tickets",
        "patient_a",
        data={"kind": "account_help", "summary": "Different summary"},
        headers={"Idempotency-Key": "ticket-create-1"},
    )
    assert mismatch.status_code == 409
    assert mismatch.json()["error"]["code"] == "idempotency_mismatch"

    # Patient replies with If-Match; stale If-Match returns 412.
    reply = env.call(
        "POST",
        f"/tickets/{ticket['id']}/replies",
        "patient_a",
        data={"body": "الموعد بكرة الساعة 9 صباحاً."},
        headers={"If-Match": etag_v1, "Idempotency-Key": "ticket-reply-1"},
    )
    assert reply.status_code == 201, reply.text
    assert reply.headers["ETag"] == '"2"'
    assert len(reply.json()["ticket"]["replies"]) == 2
    assert reply.json()["ticket"]["awaiting_human_response"] is True

    stale_reply = env.call(
        "POST",
        f"/tickets/{ticket['id']}/replies",
        "patient_a",
        data={"body": "Stale attempt"},
        headers={"If-Match": etag_v1, "Idempotency-Key": "ticket-reply-2"},
    )
    assert stale_reply.status_code == 412

    # Patient closes ticket cleanly; further replies rejected with 409.
    closed = env.call(
        "POST",
        f"/tickets/{ticket['id']}/close",
        "patient_a",
        data={"reason": "resolved_myself"},
        headers={"If-Match": '"2"', "Idempotency-Key": "ticket-close-1", "Accept-Language": "en-EG"},
    )
    assert closed.status_code == 200, closed.text
    assert closed.json()["ticket"]["status"] == "cancelled"
    assert closed.json()["ticket"]["closed_at"] is not None
    assert closed.json()["ticket"]["permitted_actions"] == []

    after_close = env.call(
        "POST",
        f"/tickets/{ticket['id']}/replies",
        "patient_a",
        data={"body": "Too late"},
        headers={"If-Match": '"3"', "Idempotency-Key": "ticket-reply-3"},
    )
    assert after_close.status_code == 409


def test_p13_support_ticket_cross_patient_and_audience_isolation(patient_portal_env):
    env, branches, day1, _ = patient_portal_env
    alpha = branches[0]
    slots = fetch_slots(env, alpha, day1)

    booked = env.call("POST", alpha["path"] + "/appointments", "patient_a",
                      data=terms_from_slot(alpha, slots[0]), headers={"Idempotency-Key": "help-iso-book"})
    assert booked.status_code == 201
    appt_a_id = booked.json()["receipt"]["id"]

    # Patient B cannot attach Patient A's appointment to a support ticket -> indistinguishable 404.
    steal_ref = env.call(
        "POST",
        "/tickets",
        "patient_b",
        data={"kind": "booking_issue", "summary": "Looking at another visit", "appointment_id": appt_a_id},
        headers={"Idempotency-Key": "steal-1"},
    )
    assert steal_ref.status_code == 404

    # Patient A creates a ticket; Patient B gets empty list and 404 on direct read/reply/close.
    created = env.call(
        "POST",
        "/tickets",
        "patient_a",
        data={"kind": "account_help", "summary": "Private account question"},
        headers={"Idempotency-Key": "priv-ticket-1"},
    )
    assert created.status_code == 201
    tid = created.json()["ticket"]["id"]

    assert env.call("GET", "/tickets", "patient_b").json()["items"] == []
    assert env.call("GET", f"/tickets/{tid}", "patient_b").status_code == 404
    assert env.call(
        "POST", f"/tickets/{tid}/replies", "patient_b",
        data={"body": "Intruder"}, headers={"If-Match": '"1"', "Idempotency-Key": "intrude-1"},
    ).status_code == 404
    assert env.call(
        "POST", f"/tickets/{tid}/close", "patient_b",
        data={}, headers={"If-Match": '"1"', "Idempotency-Key": "intrude-2"},
    ).status_code == 404

    # Staff cannot use patient-only /tickets routes; unauthenticated gets 401.
    assert env.call("GET", "/tickets", "receptionist_a").status_code == 403
    assert env.call("GET", "/tickets").status_code == 401
