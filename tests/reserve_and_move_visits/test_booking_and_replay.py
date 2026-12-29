"""US1 tests: single-authority booking across channels, replay idempotency, X30 lookup and 100-claim race (T03, T06)."""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from clinic_platform.identity.sessions import SESSION_COOKIE
from tests.reserve_and_move_visits.conftest import fetch_slots, terms_from_slot
from tests.secure_account_lifecycle.conftest import TRUSTED_ORIGIN


def _request_with_fresh_client(env, method: str, path: str, actor_name: str, *, data=None, key: str | None = None, headers=None):
    actor = env.actors[actor_name]
    client = TestClient(env.app, base_url=TRUSTED_ORIGIN)
    client.cookies.set(SESSION_COOKIE, actor.token)
    req_headers = {"Origin": TRUSTED_ORIGIN, "X-CSRF-Token": actor.csrf, "Accept-Language": "en-EG"}
    if key:
        req_headers["Idempotency-Key"] = key
    if headers:
        req_headers.update(headers)
    return client.request(method, "/api/v1" + path, json=data, headers=req_headers)


def test_patient_accepts_once_loses_response_replays_and_recovers_via_x30_lookup(booking_env):
    env, (alpha, _), day1, _ = booking_env
    slots = fetch_slots(env, alpha, day1)
    assert len(slots) == 8
    first_slot, second_slot = slots[0], slots[1]
    key = "patient-book-" + uuid4().hex
    payload = terms_from_slot(alpha, first_slot, source="online")

    # 1. Patient confirms once -> 201 durable receipt.
    created = env.call("POST", alpha["path"] + "/appointments", "patient_a", data=payload, key=key)
    assert created.status_code == 201, created.text
    receipt = created.json()["receipt"]
    assert receipt["status"] == "confirmed"
    assert receipt["public_reference"].startswith("CD-")
    assert receipt["amount_minor"] == 30000
    assert receipt["permitted_actions"] == ["reschedule", "cancel"]

    # Booked slot disappears immediately from Feature 008 slots AND Feature 007 live discovery next_time!
    remaining = fetch_slots(env, alpha, day1)
    assert first_slot["id"] not in {s["id"] for s in remaining}
    assert len(remaining) == 7

    # 2. Lost response replay with same Idempotency-Key & payload -> 200 identical reference, no second booking.
    replayed = env.call("POST", alpha["path"] + "/appointments", "patient_a", data=payload, key=key)
    assert replayed.status_code == 200, replayed.text
    assert replayed.json()["replayed"] is True
    assert replayed.json()["receipt"]["id"] == receipt["id"]
    assert replayed.json()["receipt"]["public_reference"] == receipt["public_reference"]

    # 3. Same key with altered payload -> 409 idempotency_mismatch.
    altered = terms_from_slot(alpha, second_slot, source="online")
    mismatch = env.call("POST", alpha["path"] + "/appointments", "patient_a", data=altered, key=key)
    assert mismatch.status_code == 409
    assert mismatch.json()["error"]["code"] == "idempotency_mismatch"

    # 4. X30 authorized lookup recovers receipt; unrelated patient & foreign staff get indistinguishable 404.
    lookup_body = {
        "clinic_id": alpha["clinic"], "branch_id": alpha["branch"],
        "operation": "booking_create", "idempotency_key": key,
    }
    found = env.call("POST", "/operations/lookup", "patient_a", data=lookup_body)
    assert found.status_code == 200, found.text
    assert found.json()["receipt"]["public_reference"] == receipt["public_reference"]
    assert found.json()["receipt"]["current_status"] == "confirmed"

    foreign_patient = env.call("POST", "/operations/lookup", "patient_b", data=lookup_body)
    foreign_staff = env.call("POST", "/operations/lookup", "owner_b", data=lookup_body)
    absent = env.call("POST", "/operations/lookup", "patient_a", data={**lookup_body, "idempotency_key": "never-used"})
    assert foreign_patient.status_code == foreign_staff.status_code == absent.status_code == 404
    assert foreign_patient.json()["error"] == foreign_staff.json()["error"] == absent.json()["error"]

    # Patient self-read works for patient_a and returns 404 for patient_b.
    own_visit = env.call("GET", f"/visits/{receipt['id']}", "patient_a")
    assert own_visit.status_code == 200 and own_visit.json()["public_reference"] == receipt["public_reference"]
    other_visit = env.call("GET", f"/visits/{receipt['id']}", "patient_b")
    assert other_visit.status_code == 404

    # Verify append-only history protection and single committed row.
    with env.db.writer.begin() as db:
        assert db.scalar(text("SELECT count(*) FROM appointments")) == 1
        assert db.scalar(text("SELECT count(*) FROM appointment_history")) == 1
        assert db.scalar(text("SELECT count(*) FROM outbox_events WHERE kind = 'appointment.confirmed'")) == 1
        with pytest.raises(DBAPIError):
            db.execute(text("DELETE FROM appointment_history"))


def test_all_channels_share_authority_and_provisional_patient_registration_enforces_roles(booking_env):
    env, (alpha, _), day1, _ = booking_env
    slots = fetch_slots(env, alpha, day1)

    # Patient and doctor cannot register provisional clinic patients; foreign owner gets 404.
    reg_body = {"display_name": "Walk-in Patient", "phone": "+201001112233"}
    assert env.call("POST", alpha["path"] + "/patients", "patient_a", data=reg_body).status_code == 403
    assert env.call("POST", alpha["path"] + "/patients", "doctor_1", data=reg_body).status_code == 403
    assert env.call("POST", alpha["path"] + "/patients", "owner_b", data=reg_body).status_code == 404

    # Receptionist registers provisional patient -> 201.
    reg = env.call("POST", alpha["path"] + "/patients", "receptionist_a", data=reg_body)
    assert reg.status_code == 201, reg.text
    cp_id = reg.json()["receipt"]["id"]

    # Receptionist books phone (slot 0), founder books walk_in (slot 1), patient_a books assisted (slot 2).
    phone = env.call("POST", alpha["path"] + "/appointments", "receptionist_a",
                     data=terms_from_slot(alpha, slots[0], source="phone", clinic_patient_id=cp_id))
    walk_in = env.call("POST", alpha["path"] + "/appointments", "founder",
                       data=terms_from_slot(alpha, slots[1], source="walk_in", clinic_patient_id=cp_id))
    assisted = env.call("POST", alpha["path"] + "/appointments", "patient_a",
                        data=terms_from_slot(alpha, slots[2], source="assisted"))
    assert phone.status_code == walk_in.status_code == assisted.status_code == 201
    # Patient cannot use staff-only phone source -> 403.
    bad_source = env.call("POST", alpha["path"] + "/appointments", "patient_a",
                          data=terms_from_slot(alpha, slots[3], source="phone"))
    assert bad_source.status_code == 403


def test_100_concurrent_claims_yield_exactly_one_winner_and_adjacent_slots_succeed(booking_env):
    env, (alpha, _), day1, _ = booking_env
    slots = fetch_slots(env, alpha, day1)
    contested, adjacent = slots[0], slots[1]

    reg = env.call("POST", alpha["path"] + "/patients", "receptionist_a",
                   data={"display_name": "Desk Contender", "phone": "+201009998877"})
    assert reg.status_code == 201
    cp_id = reg.json()["receipt"]["id"]

    # Prepare 100 concurrent contenders across online, assisted, phone, and walk_in channels.
    contenders = []
    for idx in range(100):
        mode = idx % 4
        if mode == 0:
            contenders.append(("patient_a", terms_from_slot(alpha, contested, source="online"), f"race-{idx}"))
        elif mode == 1:
            contenders.append(("patient_b", terms_from_slot(alpha, contested, source="assisted"), f"race-{idx}"))
        elif mode == 2:
            contenders.append(("receptionist_a", terms_from_slot(alpha, contested, source="phone", clinic_patient_id=cp_id), f"race-{idx}"))
        else:
            contenders.append(("founder", terms_from_slot(alpha, contested, source="walk_in", clinic_patient_id=cp_id), f"race-{idx}"))

    def claim(item):
        actor_name, payload, key = item
        return _request_with_fresh_client(env, "POST", alpha["path"] + "/appointments", actor_name, data=payload, key=key)

    with ThreadPoolExecutor(max_workers=10) as pool:
        responses = list(pool.map(claim, contenders))

    statuses = [r.status_code for r in responses]
    assert statuses.count(201) == 1, f"Expected 1 winner, got {statuses.count(201)}: {set(statuses)}"
    assert statuses.count(409) == 99

    with env.db.writer.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM appointments WHERE slot_id = :s AND status = 'confirmed'"), {"s": contested["id"]}) == 1
        assert db.scalar(text("SELECT count(*) FROM appointment_history")) == 1
        assert db.scalar(text("SELECT count(*) FROM outbox_events WHERE kind = 'appointment.confirmed'")) == 1

    # Adjacent non-overlapping buffered slot succeeds cleanly.
    adj = env.call("POST", alpha["path"] + "/appointments", "patient_b",
                   data=terms_from_slot(alpha, adjacent, source="online"))
    assert adj.status_code == 201, adj.text
