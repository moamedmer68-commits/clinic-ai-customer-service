"""Feature 018 (P05) self-only favorites tests — US1, unpublished doctor hiding, delegate isolation, erasure cleanup."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import text

from tests.delegate_patient_access.conftest import (
    delegation_env,  # noqa: F401
    patient_id_for,
    seed_evidence_file,
)
from tests.reserve_and_move_visits.conftest import fetch_slots, terms_from_slot


def test_us1_remove_favorite_affects_only_own_list_and_leaves_visits_untouched(delegation_env):
    env, branches, day1, _day2 = delegation_env
    doc1 = branches[0]["doctor_id"]
    doc2 = branches[1]["doctor_id"]

    # Beneficiary saves two favorite doctors; outsider_patient also saves doc1.
    r1 = env.call("PUT", f"/me/favorites/{doc1}", "beneficiary")
    assert r1.status_code == 201, r1.text
    assert r1.json()["created"] is True
    # Idempotent PUT returns 200
    r1_dup = env.call("PUT", f"/me/favorites/{doc1}", "beneficiary")
    assert r1_dup.status_code == 200, r1_dup.text
    assert r1_dup.json()["created"] is False

    r2 = env.call("PUT", f"/me/favorites/{doc2}", "beneficiary")
    assert r2.status_code == 201, r2.text

    other_save = env.call("PUT", f"/me/favorites/{doc1}", "outsider_patient")
    assert other_save.status_code == 201, other_save.text

    # Beneficiary books an appointment with doc1 before removing doc1 from favorites.
    slot = fetch_slots(env, branches[0], day1)[0]
    booked = env.call("POST", branches[0]["path"] + "/appointments", "beneficiary", data={
        **terms_from_slot(branches[0], slot), "slot_id": slot["id"], "source": "online",
    })
    assert booked.status_code == 201, booked.text
    appt_id = booked.json()["receipt"]["id"]

    # Remove doc1 from beneficiary's favorites.
    removed = env.call("DELETE", f"/me/favorites/{doc1}", "beneficiary")
    assert removed.status_code == 204

    # Beneficiary's list now has only doc2.
    ben_favs = env.call("GET", "/me/favorites", "beneficiary")
    assert ben_favs.status_code == 200
    assert [item["doctor_id"] for item in ben_favs.json()["items"]] == [doc2]

    # Outsider patient's favorites are completely untouched!
    out_favs = env.call("GET", "/me/favorites", "outsider_patient")
    assert out_favs.status_code == 200
    assert [item["doctor_id"] for item in out_favs.json()["items"]] == [doc1]

    # Beneficiary's booked visit with doc1 is completely untouched!
    visits = env.call("GET", "/me/appointments?bucket=upcoming", "beneficiary")
    assert visits.status_code == 200
    assert [v["id"] for v in visits.json()["items"]] == [appt_id]
    assert visits.json()["items"][0]["status"] == "confirmed"


def test_unpublished_or_suspended_doctor_hidden_from_favorites(delegation_env):
    env, branches, _day1, _day2 = delegation_env
    doc1 = branches[0]["doctor_id"]
    doc2 = branches[1]["doctor_id"]

    # Unknown doctor UUID returns 404 on PUT
    missing = env.call("PUT", f"/me/favorites/{uuid4()}", "beneficiary")
    assert missing.status_code == 404

    assert env.call("PUT", f"/me/favorites/{doc1}", "beneficiary").status_code == 201
    assert env.call("PUT", f"/me/favorites/{doc2}", "beneficiary").status_code == 201

    # Suspend doc1 -> immediately hidden from GET /me/favorites without exposing stale details
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE doctors SET status = 'suspended' WHERE id = :d"), {"d": doc1})

    favs = env.call("GET", "/me/favorites", "beneficiary")
    assert favs.status_code == 200
    body = favs.json()
    assert [item["doctor_id"] for item in body["items"]] == [doc2]
    assert "سارة منصور" not in favs.text
    assert "Sara Mansour" not in favs.text

    # Trying to save suspended doctor returns 404
    assert env.call("PUT", f"/me/favorites/{doc1}", "outsider_patient").status_code == 404


def test_delegate_never_sees_beneficiary_favorites_and_erasure_removes_favorites(delegation_env):
    env, branches, day1, _day2 = delegation_env
    doc1 = branches[0]["doctor_id"]
    doc2 = branches[1]["doctor_id"]
    ben_pid = patient_id_for(env, "beneficiary")

    # Beneficiary saves doc1 and doc2
    assert env.call("PUT", f"/me/favorites/{doc1}", "beneficiary").status_code == 201
    assert env.call("PUT", f"/me/favorites/{doc2}", "beneficiary").status_code == 201

    # Create & approve an active full-rights delegation for `delegate`
    evidence_id = seed_evidence_file(env, "beneficiary")
    now = datetime.now(timezone.utc)
    req = env.call("POST", "/me/delegations", "beneficiary", data={
        "delegate_user_id": str(env.actors["delegate"].id),
        "authority": "family_member",
        "rights": ["view", "book", "reschedule", "cancel"],
        "evidence_file_id": evidence_id,
        "valid_from": (now - timedelta(minutes=5)).isoformat(),
        "expires_at": (now + timedelta(days=10)).isoformat(),
    })
    assert req.status_code == 201, req.text
    del_id = req.json()["delegation"]["id"]

    dec = env.call(
        "POST",
        f"/admin/delegations/{del_id}/decision",
        "super_admin",
        data={"decision": "approve", "reason_code": "verified_family_id"},
        headers={"If-Match": '"1"'},
    )
    assert dec.status_code == 200, dec.text

    # Delegate's GET /me/favorites NEVER includes beneficiary's saved doctors
    del_favs = env.call("GET", "/me/favorites", "delegate")
    assert del_favs.status_code == 200
    assert del_favs.json()["items"] == []

    # Book a delegated appointment first so we verify historic appointments.actor_id survives erasure
    slot = fetch_slots(env, branches[0], day1)[0]
    booked = env.call(
        "POST",
        branches[0]["path"] + "/delegated-appointments",
        "delegate",
        data={
            "delegation_id": del_id,
            "beneficiary_patient_id": ben_pid,
            "slot_id": slot["id"],
            "service_id": branches[0]["service"],
            "expected_amount_minor": slot["amount_minor"],
            "expected_policy_version": slot["policy_version"],
            "expected_starts_at": slot["starts_at"],
            "expected_ends_at": slot["ends_at"],
            "expected_price_version": slot["price_version"],
        },
    )
    assert booked.status_code == 201, booked.text
    appt_id = booked.json()["receipt"]["id"]

    # Trigger beneficiary privacy erasure via Feature 011
    erasure_req = env.call("POST", "/me/privacy-requests", "beneficiary", data={
        "kind": "erasure",
        "note": "synthetic_erasure_018",
    })
    assert erasure_req.status_code == 202, erasure_req.text
    pr_id = erasure_req.json()["privacy_request"]["id"]

    erasure_approve = env.call(
        "POST",
        f"/admin/privacy/{pr_id}/decision",
        "super_admin",
        data={"decision": "approve", "reason": "Approved synthetic erasure for 018"},
    )
    assert erasure_approve.status_code == 200, erasure_approve.text

    # Favorites are deleted, delegation is revoked, and historic appointments.actor_id is unchanged!
    with env.db.writer.connect() as db:
        fav_count = db.scalar(text("SELECT count(*) FROM favorites WHERE patient_id = :p"), {"p": ben_pid})
        assert fav_count == 0
        del_status, del_revoked = db.execute(
            text("SELECT status, revoked_at FROM patient_delegations WHERE id = :id"),
            {"id": del_id},
        ).one()
        assert del_status == "revoked"
        assert del_revoked is not None
        hist_actor = db.scalar(text("SELECT actor_id FROM appointments WHERE id = :a"), {"a": appt_id})
        assert hist_actor == env.actors["delegate"].id

    # Former delegate immediately gets 404 on read
    assert env.call("GET", f"/me/delegations/{del_id}/appointments", "delegate").status_code == 404
