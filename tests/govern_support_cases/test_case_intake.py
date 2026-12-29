"""US1 & SC-002: Offline-assistant durable intake, 20-case SLA batch, delivery failure & persistence fallback."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy.exc import OperationalError


def test_us1_offline_assistant_intake_and_sc002_twenty_cases(support_gov_env):
    env = support_gov_env["env"]
    branch_a1 = support_gov_env["branch_a1"]
    assert env.app.state.graph is None  # AI assistant is offline

    # SC-002: 20 synthetic cases (mix of urgent/routine, patient & staff handoffs, ar-EG & en-EG)
    references = set()
    for idx in range(20):
        key = f"sc002-case-{idx}-{uuid4().hex}"
        is_urgent = idx % 2 == 0
        locale = "ar-EG" if idx % 2 == 0 else "en-EG"
        actor = "patient_p" if idx < 15 else "receptionist_a"
        path = "/support/cases" if idx < 15 else branch_a1["path"] + "/handoffs"
        body = (
            {
                "clinic_id": branch_a1["clinic_id"],
                "branch_id": branch_a1["branch_id"],
                "kind": "booking_issue" if idx < 15 else "handoff",
                "priority": "urgent" if is_urgent else "routine",
                "summary": f"Failed booking while assistant offline #{idx}",
                "locale": locale,
            }
            if idx < 15
            else {
                "kind": "handoff",
                "priority": "urgent" if is_urgent else "routine",
                "summary": f"Staff handoff escalation #{idx}",
                "locale": locale,
            }
        )
        res = env.call("POST", path, actor, data=body, key=key, locale=locale)
        assert res.status_code == 201, res.text
        payload = res.json()
        assert payload["replayed"] is False
        case = payload["case"]
        assert case["public_reference"].startswith("HD-")
        assert case["assigned_to"] == str(env.actors["receptionist_a"].id)
        assert case["assigned_owner_name"] == "ندى مصطفى"
        assert case["due_at"] is not None
        assert case["status"] == "pending"
        assert case["delivery_status"] == "saved"
        assert case["contact_claimed"] is False
        assert case["contact_evidence"] is None
        references.add(case["public_reference"])

        # Repeat exact same intake with same Idempotency-Key -> ZERO duplicate tickets
        replay = env.call("POST", path, actor, data=body, key=key, locale=locale)
        assert replay.status_code == 200, replay.text
        assert replay.json()["replayed"] is True
        assert replay.json()["case"]["id"] == case["id"]
        assert replay.json()["case"]["public_reference"] == case["public_reference"]

    assert len(references) == 20

    # Staff inbox lists exactly the 20 durable cases (zero duplicates)
    listing = env.call(
        "GET",
        f"/support/cases?clinic_id={branch_a1['clinic_id']}&branch_id={branch_a1['branch_id']}&limit=50",
        "receptionist_a",
    )
    assert listing.status_code == 200, listing.text
    items = listing.json()["items"]
    assert len(items) == 20
    assert all(item["assigned_to"] and item["due_at"] and not item["contact_claimed"] for item in items)

    # Reusing an Idempotency-Key with a different payload returns 409 idempotency_mismatch
    dup_key = f"mismatch-{uuid4().hex}"
    r1 = env.call(
        "POST",
        "/support/cases",
        "patient_p",
        data={
            "clinic_id": branch_a1["clinic_id"],
            "branch_id": branch_a1["branch_id"],
            "kind": "booking_issue",
            "priority": "urgent",
            "summary": "First complaint text",
        },
        key=dup_key,
    )
    assert r1.status_code == 201
    r2 = env.call(
        "POST",
        "/support/cases",
        "patient_p",
        data={
            "clinic_id": branch_a1["clinic_id"],
            "branch_id": branch_a1["branch_id"],
            "kind": "booking_issue",
            "priority": "urgent",
            "summary": "Different complaint text",
        },
        key=dup_key,
    )
    assert r2.status_code == 409
    assert r2.json()["error"]["code"] == "idempotency_mismatch"


def test_disabled_delivery_keeps_case_saved_without_false_contact_claim(support_gov_env):
    env = support_gov_env["env"]
    branch_a1 = support_gov_env["branch_a1"]
    env.app.state.support_governance.delivery_disabled = True
    try:
        key = f"delivery-down-{uuid4().hex}"
        res = env.call(
            "POST",
            "/support/cases",
            "patient_p",
            data={
                "clinic_id": branch_a1["clinic_id"],
                "branch_id": branch_a1["branch_id"],
                "kind": "booking_issue",
                "priority": "urgent",
                "summary": "Booking failed while notifications worker is down",
                "locale": "ar-EG",
            },
            key=key,
            locale="ar-EG",
        )
        assert res.status_code == 201, res.text
        case = res.json()["case"]
        assert case["public_reference"].startswith("HD-")
        assert case["assigned_to"] == str(env.actors["receptionist_a"].id)
        assert case["delivery_status"] == "failed"
        assert case["contact_claimed"] is False

        # Repeating intake while delivery is down still returns the exact same single ticket
        retry = env.call(
            "POST",
            "/support/cases",
            "patient_p",
            data={
                "clinic_id": branch_a1["clinic_id"],
                "branch_id": branch_a1["branch_id"],
                "kind": "booking_issue",
                "priority": "urgent",
                "summary": "Booking failed while notifications worker is down",
                "locale": "ar-EG",
            },
            key=key,
            locale="ar-EG",
        )
        assert retry.status_code == 200
        assert retry.json()["replayed"] is True
        assert retry.json()["case"]["id"] == case["id"]

        # Branch inbox shows failed delivery alert visibly without claiming delivery
        alerts = env.call("GET", branch_a1["path"] + "/alerts", "receptionist_a")
        assert alerts.status_code == 200, alerts.text
        matching = [n for n in alerts.json()["items"] if n["ticket_id"] == case["id"]]
        assert len(matching) == 1
        assert matching[0]["status"] == "failed"
        assert matching[0]["error_code"] == "delivery_unavailable"
    finally:
        env.app.state.support_governance.delivery_disabled = False


def test_missing_fallback_owner_and_persistence_failure_return_503_with_direct_contact(support_gov_env, monkeypatch):
    env = support_gov_env["env"]
    branch_a1 = support_gov_env["branch_a1"]
    branch_a2 = support_gov_env["branch_a2"]

    # Branch A2 has NO support_routing_configs configured -> 503 + approved fallback contact + ZERO ticket ID
    missing = env.call(
        "POST",
        "/support/cases",
        "patient_p",
        data={
            "clinic_id": branch_a2["clinic_id"],
            "branch_id": branch_a2["branch_id"],
            "kind": "booking_issue",
            "priority": "urgent",
            "summary": "Need help at Zamalek branch",
            "locale": "ar-EG",
        },
        key=f"no-owner-{uuid4().hex}",
        locale="ar-EG",
    )
    assert missing.status_code == 503, missing.text
    body = missing.json()
    assert body["error"]["code"] == "fallback_owner_unconfigured"
    assert "+20227359999" in body["fallback_contact_ar"]
    assert "+20227359999" in body["fallback_contact_en"]
    assert "case" not in body
    assert "public_reference" not in body

    # T23: Simulate database persistence failure on write -> 503 + approved clinic fallback contact + ZERO fake ticket ID
    svc = env.app.state.support_governance
    real_engine = svc.engine

    class _FailingConn:
        def __enter__(self):
            raise OperationalError("INSERT INTO support_tickets", {}, Exception("db down"))

        def __exit__(self, *args):
            return False

    class _FailingEngine:
        def begin(self):
            return _FailingConn()

    monkeypatch.setattr(svc, "engine", _FailingEngine())
    failed = env.call(
        "POST",
        "/support/cases",
        "patient_p",
        data={
            "clinic_id": branch_a1["clinic_id"],
            "branch_id": branch_a1["branch_id"],
            "kind": "booking_issue",
            "priority": "urgent",
            "summary": "DB outage during intake",
            "locale": "en-EG",
        },
        key=f"db-fail-{uuid4().hex}",
        locale="en-EG",
    )
    monkeypatch.setattr(svc, "engine", real_engine)
    assert failed.status_code == 503, failed.text
    fbody = failed.json()
    assert fbody["error"]["code"] == "unavailable"
    assert fbody["fallback_contact_en"]
    assert fbody["fallback_contact_ar"]
    assert fbody["staffed_hours"]["tz"] == "Africa/Cairo"
    assert "case" not in fbody
    assert "public_reference" not in fbody
