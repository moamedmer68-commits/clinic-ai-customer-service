"""US2: Overdue escalation across closed shifts, reassignment with history & gap-free patient replies."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import text


def test_us2_overdue_escalation_reassignment_and_internal_note_isolation(support_gov_env):
    env = support_gov_env["env"]
    branch_a1 = support_gov_env["branch_a1"]

    # Patient opens an urgent case while assistant is offline
    created = env.call(
        "POST",
        "/support/cases",
        "patient_p",
        data={
            "clinic_id": branch_a1["clinic_id"],
            "branch_id": branch_a1["branch_id"],
            "kind": "booking_issue",
            "priority": "urgent",
            "summary": "Card attempt timed out while assistant was offline",
            "locale": "en-EG",
        },
        key=f"us2-create-{uuid4().hex}",
    )
    assert created.status_code == 201, created.text
    case = created.json()["case"]
    case_id = case["id"]

    # Simulate closed shift / overdue deadline by pushing due_at into the past
    with env.db.writer.begin() as db:
        db.execute(
            text("UPDATE support_tickets SET due_at = clock_timestamp() - interval '6 hours' WHERE id = :id"),
            {"id": case_id},
        )

    # Trigger overdue escalation scan (restarts from durable due_at across closed shift)
    esc = env.call(
        "POST",
        "/support/cases/escalate-overdue",
        "manager_a",
        data={"clinic_id": branch_a1["clinic_id"], "branch_id": branch_a1["branch_id"]},
        key=f"us2-esc-{uuid4().hex}",
    )
    assert esc.status_code == 200, esc.text
    esc_body = esc.json()
    assert esc_body["escalated_count"] == 1
    assert esc_body["items"][0]["id"] == case_id
    assert esc_body["items"][0]["escalated_to"] == str(env.actors["manager_a"].id)
    assert esc_body["items"][0]["escalated_to_name"]

    # Reassign from receptionist_a to receptionist_a2 & acknowledge (never claims contact!)
    current_v = esc_body["items"][0]["version"]
    stale = env.call(
        "PATCH",
        f"/support/cases/{case_id}",
        "manager_a",
        data={"status": "acknowledged", "assigned_to": str(env.actors["receptionist_a2"].id)},
        headers={"If-Match": '"1"'},
        key=f"us2-stale-{uuid4().hex}",
    )
    assert stale.status_code == 412

    reassigned = env.call(
        "PATCH",
        f"/support/cases/{case_id}",
        "manager_a",
        data={"status": "acknowledged", "assigned_to": str(env.actors["receptionist_a2"].id)},
        headers={"If-Match": f'"{current_v}"'},
        key=f"us2-reassign-{uuid4().hex}",
    )
    assert reassigned.status_code == 200, reassigned.text
    case = reassigned.json()["case"]
    assert case["status"] == "acknowledged"
    assert case["assigned_to"] == str(env.actors["receptionist_a2"].id)
    assert case["assigned_owner_name"] == "يوسف عماد"
    assert case["contact_claimed"] is False  # Acknowledge alone NEVER claims patient contact!

    # Shift manager adds a PRIVATE internal staff note
    internal_note = env.call(
        "POST",
        f"/support/cases/{case_id}/replies",
        "manager_a",
        data={
            "audience": "internal",
            "body": "INTERNAL-ONLY: Check shift drawer log and doctor slot hold before calling patient.",
        },
        headers={"If-Match": f'"{case["version"]}"'},
        key=f"us2-internal-{uuid4().hex}",
    )
    assert internal_note.status_code == 201, internal_note.text
    case = internal_note.json()["case"]

    # New owner (receptionist_a2) adds a requester-visible reply
    public_reply = env.call(
        "POST",
        f"/support/cases/{case_id}/replies",
        "receptionist_a2",
        data={
            "audience": "requester",
            "body": "Hello Salma, we reviewed your request and reserved a morning check-in slot for you.",
        },
        headers={"If-Match": f'"{case["version"]}"'},
        key=f"us2-public-{uuid4().hex}",
    )
    assert public_reply.status_code == 201, public_reply.text
    case = public_reply.json()["case"]

    # New owner sees FULL history including internal note (sequences 1, 2, 3)
    staff_view = env.call("GET", f"/support/cases/{case_id}", "receptionist_a2")
    assert staff_view.status_code == 200, staff_view.text
    staff_replies = staff_view.json()["replies"]
    assert [r["sequence"] for r in staff_replies] == [1, 2, 3]
    assert [r["audience"] for r in staff_replies] == ["requester", "internal", "requester"]
    assert [r["visible_sequence"] for r in staff_replies] == [1, None, 2]
    assert any("INTERNAL-ONLY" in r["body"] for r in staff_replies)

    # Patient via Feature 013 sees ONLY addressed requester replies numbered contiguously 1, 2 (ZERO gaps, ZERO internal note!)
    pat_view = env.call("GET", f"/support/cases/{case_id}", "patient_p")
    assert pat_view.status_code == 200, pat_view.text
    pat_replies = pat_view.json()["replies"]
    assert [r["sequence"] for r in pat_replies] == [1, 2]
    assert all(r["audience"] == "requester" for r in pat_replies)
    assert all("INTERNAL-ONLY" not in r["body"] for r in pat_replies)

    # Patient via Feature 010 (/api/v1/tickets/{id}) ALSO sees contiguous 1, 2 and ZERO internal notes!
    portal_view = env.call("GET", f"/tickets/{case_id}", "patient_p")
    assert portal_view.status_code == 200, portal_view.text
    portal_replies = portal_view.json()["replies"]
    assert [r["sequence"] for r in portal_replies] == [1, 2]
    assert all("INTERNAL-ONLY" not in r["body"] for r in portal_replies)
    assert portal_view.json()["awaiting_human_response"] is False

    # Patient cannot post an internal note -> 403
    pat_internal = env.call(
        "POST",
        f"/support/cases/{case_id}/replies",
        "patient_p",
        data={"audience": "internal", "body": "Trying to post internal note"},
        headers={"If-Match": f'"{case["version"]}"'},
        key=f"us2-pat-internal-{uuid4().hex}",
    )
    assert pat_internal.status_code == 403

    # Explicit contact evidence marks contact_claimed = True & delivery_status = 'delivered'
    contacted = env.call(
        "PATCH",
        f"/support/cases/{case_id}",
        "receptionist_a2",
        data={
            "contact_evidence": {
                "channel": "phone",
                "provider_ref": "CALL-LOG-2026-091",
                "contacted_at": (datetime.now(timezone.utc) - timedelta(minutes=2)).isoformat(),
            }
        },
        headers={"If-Match": f'"{case["version"]}"'},
        key=f"us2-contact-{uuid4().hex}",
    )
    assert contacted.status_code == 200, contacted.text
    assert contacted.json()["case"]["contact_claimed"] is True
    assert contacted.json()["case"]["delivery_status"] == "delivered"
