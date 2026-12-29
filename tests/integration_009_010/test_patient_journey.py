"""Integration journey (009+010 over 001-008): discovery -> live slots -> booking -> receipt -> manage -> support."""

from fastapi.testclient import TestClient

from tests.manage_patient_visits.conftest import patient_portal_env  # noqa: F401\nfrom tests.verify_clinic_directory.conftest import directory_env, identity_postgres, migrate  # noqa: F401
from tests.reserve_and_move_visits.conftest import confirm_terms_from_slot, fetch_slots, terms_from_slot
from tests.secure_account_lifecycle.conftest import TRUSTED_ORIGIN


def test_full_patient_journey_from_discovery_to_cancellation(patient_portal_env):
    env, (alpha, beta), day1, day2 = patient_portal_env
    web = TestClient(env.app, base_url=TRUSTED_ORIGIN)

    # 1. Anonymous discovery (007) shows the verified doctor with live 008 availability on day1 only for Alpha.
    found = web.get("/api/v1/directory/doctors", params={"date": day1.isoformat()}, headers={"Accept-Language": "en-EG"})
    assert found.status_code == 200, found.text
    assert "Sara Mansour" in found.text
    assert alpha["clinic"] in found.text or alpha["branch"] in found.text

    # 2. Live slots (008) -> booking (009) with exact terms.
    slots = fetch_slots(env, alpha, day1)
    assert len(slots) == 8
    created = env.call("POST", alpha["path"] + "/appointments", "patient_a",
                       data=terms_from_slot(alpha, slots[0]), headers={"Idempotency-Key": "journey-book"})
    assert created.status_code == 201, created.text
    receipt = created.json()["receipt"]
    assert receipt["status"] == "confirmed" and receipt["public_reference"].startswith("CD-")
    assert receipt["amount_minor"] == 30000 and receipt["currency"] == "EGP"

    # 3. Booked slot is subtracted from live availability.
    assert slots[0]["id"] not in {s["id"] for s in fetch_slots(env, alpha, day1)}

    # 4. Receipt re-opened via visit detail (009) and listed once under the patient's own visits (010).
    detail = env.call("GET", f"/visits/{receipt['id']}", "patient_a")
    assert detail.status_code == 200 and detail.json()["public_reference"] == receipt["public_reference"]
    mine = env.call("GET", "/me/appointments?bucket=upcoming", "patient_a")
    assert mine.status_code == 200
    assert [i["public_reference"] for i in mine.json()["items"]] == [receipt["public_reference"]]

    # 5. Another patient neither sees nor opens it.
    assert env.call("GET", "/me/appointments?bucket=upcoming", "patient_b").json()["items"] == []
    assert env.call("GET", f"/visits/{receipt['id']}", "patient_b").status_code == 404

    # 6. Move atomically to another slot (If-Match) -> one successor, original retired.
    target = slots[2]
    moved = env.call("POST", f"{alpha['path']}/appointments/{receipt['id']}/reschedule", "patient_a",
                     data={**confirm_terms_from_slot(alpha, target), "target_slot_id": target["id"],
                           "reason_code": "visit_rescheduled"},
                     headers={"If-Match": f'"{receipt["version"]}"', "Idempotency-Key": "journey-move"})
    assert moved.status_code in (200, 201), moved.text
    assert slots[0]["id"] in {s["id"] for s in fetch_slots(env, alpha, day1)}  # old slot freed
    upcoming = env.call("GET", "/me/appointments?bucket=upcoming", "patient_a").json()["items"]
    assert len(upcoming) == 1 and upcoming[0]["id"] != receipt["id"]
    current = upcoming[0]

    # 7. AI-offline support ticket linked to the visit (010 P13).
    ticket = env.call("POST", "/tickets", "patient_a",
                      data={"kind": "reschedule_help", "summary": "Need to confirm arrival time",
                            "appointment_id": current["id"]},
                      headers={"Idempotency-Key": "journey-ticket"})
    assert ticket.status_code == 201, ticket.text

    # 8. Cancel under current policy -> moves to past bucket; slot returns to inventory.
    cancelled = env.call("POST", f"{alpha['path']}/appointments/{current['id']}/cancel", "patient_a",
                         data={"reason_code": "patient_change", "expected_policy_version": current["policy_version"]},
                         headers={"If-Match": f'"{current["version"]}"', "Idempotency-Key": "journey-cancel"})
    assert cancelled.status_code == 200, cancelled.text
    assert env.call("GET", "/me/appointments?bucket=upcoming", "patient_a").json()["items"] == []
    past = env.call("GET", "/me/appointments?bucket=past", "patient_a").json()["items"]
    assert len(past) >= 1
    assert len(fetch_slots(env, alpha, day1)) == 8
