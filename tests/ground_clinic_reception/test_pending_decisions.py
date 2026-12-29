"""US2 tests: E01 disambiguation, E09 invalidation on correction, bound Feature 009 execution, E03 race, E05 expiry, E06 replay & E07 terms drift."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import text

from clinic_platform.identity.crypto import token_digest
from tests.ground_clinic_reception.conftest import fetch_slots, terms_from_slot


def test_us2_same_name_disambiguation_correction_invalidation_and_real_009_move(assistant_env):
    env, data, tomorrow = assistant_env
    clinic_a = data["clinic_a"]
    branch_a1 = data["branch_a1"]
    a1_ahmed1 = data["a1_ahmed1"]
    a1_ahmed2 = data["a1_ahmed2"]

    # Seed an existing confirmed visit for Patient P via real Feature 009 BookingService
    slots_1 = fetch_slots(env, a1_ahmed1, tomorrow)
    slots_2 = fetch_slots(env, a1_ahmed2, tomorrow)
    assert len(slots_1) >= 2 and len(slots_2) >= 1

    initial_book = env.call(
        "POST",
        a1_ahmed1["path"] + "/appointments",
        "patient_p",
        data=terms_from_slot(a1_ahmed1, slots_1[0]),
        key=f"us2-init-{uuid4().hex}",
    )
    assert initial_book.status_code == 201, initial_book.text
    appt = initial_book.json()["receipt"]

    conv = env.call(
        "POST",
        f"/clinics/{clinic_a}/conversations",
        "patient_p",
        data={"branch_id": branch_a1, "locale": "ar-EG"},
    ).json()["conversation"]
    cid, ver = conv["id"], conv["version"]

    # E01: Ask to move to "د. أحمد منصور" (two distinct doctors with identical display name in Branch A1!)
    disamb = env.call(
        "POST",
        f"/clinics/{clinic_a}/conversations/{cid}/messages",
        "patient_p",
        data={"body": "عايز أعدل موعدي مع د. أحمد منصور", "client_ref": "us2-e01"},
        headers={"If-Match": f'"{ver}"'},
        key=f"us2-e01-{uuid4().hex}",
    )
    assert disamb.status_code == 200, disamb.text
    assert disamb.json()["intent"] == "clarify_disambiguate"
    assert disamb.json()["pending_action"] is None
    assert len(disamb.json()["candidates"]) >= 2
    ver = disamb.json()["conversation"]["version"]

    # Stage a specific move proposal to slots_2[0]
    stage = env.call(
        "POST",
        f"/clinics/{clinic_a}/conversations/{cid}/messages",
        "patient_p",
        data={
            "body": "انقل الموعد للموعد ده",
            "client_ref": "us2-stage-1",
            "selected_appointment_id": appt["id"],
            "selected_slot_id": slots_2[0]["id"],
        },
        headers={"If-Match": f'"{ver}"'},
        key=f"us2-stage-1-{uuid4().hex}",
    )
    assert stage.status_code == 200, stage.text
    pending = stage.json()["pending_action"]
    assert pending is not None and pending["operation"] == "reschedule"
    ver = stage.json()["conversation"]["version"]

    # US2 / E09: Patient says "أيوه بس غير الفرع" -> old proposal MUST be invalidated, ZERO appointment writes!
    corr = env.call(
        "POST",
        f"/clinics/{clinic_a}/conversations/{cid}/messages",
        "patient_p",
        data={"body": "أيوه بس غير الفرع", "client_ref": "us2-corr"},
        headers={"If-Match": f'"{ver}"'},
        key=f"us2-corr-{uuid4().hex}",
    )
    assert corr.status_code == 200, corr.text
    assert corr.json()["intent"] == "proposal_invalidated"
    assert corr.json()["pending_action"] is None
    ver = corr.json()["conversation"]["version"]

    # Confirm original appointment is STILL confirmed and untouched in DB
    still_orig = env.call("GET", f"/visits/{appt['id']}", "patient_p")
    assert still_orig.status_code == 200 and still_orig.json()["status"] == "confirmed"

    # Attempt to confirm the invalidated old proposal MUST fail (409)!
    stale_confirm = env.call(
        "POST",
        f"/clinics/{clinic_a}/branches/{branch_a1}/actions/{pending['id']}/decision",
        "patient_p",
        data={"decision": "confirm", "conversation_version": pending["conversation_version"]},
        headers={"If-Match": f'"{pending["expected_version"]}"'},
        key=f"us2-stale-{uuid4().hex}",
    )
    assert stale_confirm.status_code == 409

    # Stage fresh move proposal to slots_1[1] and confirm via exact bound decision -> executes through REAL Feature 009!
    stage2 = env.call(
        "POST",
        f"/clinics/{clinic_a}/conversations/{cid}/messages",
        "patient_p",
        data={
            "body": "عدل الموعد للوقت الجديد",
            "client_ref": "us2-stage-2",
            "selected_appointment_id": appt["id"],
            "selected_slot_id": slots_1[1]["id"],
        },
        headers={"If-Match": f'"{ver}"'},
        key=f"us2-stage-2-{uuid4().hex}",
    )
    assert stage2.status_code == 200, stage2.text
    p2 = stage2.json()["pending_action"]
    assert p2 is not None

    dec_key = f"us2-confirm-{uuid4().hex}"
    dec = env.call(
        "POST",
        f"/clinics/{clinic_a}/branches/{branch_a1}/actions/{p2['id']}/decision",
        "patient_p",
        data={"decision": "confirm", "conversation_version": p2["conversation_version"]},
        headers={"If-Match": f'"{p2["expected_version"]}"'},
        key=dec_key,
    )
    assert dec.status_code == 200, dec.text
    assert dec.json()["outcome"] == "executed"
    assert dec.json()["action"]["outcome_ref"].startswith("CD-")

    # E06: Replay same Idempotency-Key returns identical receipt; altered payload under same key returns 409!
    replay = env.call(
        "POST",
        f"/clinics/{clinic_a}/branches/{branch_a1}/actions/{p2['id']}/decision",
        "patient_p",
        data={"decision": "confirm", "conversation_version": p2["conversation_version"]},
        headers={"If-Match": f'"{p2["expected_version"]}"'},
        key=dec_key,
    )
    assert replay.status_code == 200
    assert replay.json()["replayed"] is True
    assert replay.json()["action"]["outcome_ref"] == dec.json()["action"]["outcome_ref"]

    mismatch = env.call(
        "POST",
        f"/clinics/{clinic_a}/branches/{branch_a1}/actions/{p2['id']}/decision",
        "patient_p",
        data={"decision": "decline", "conversation_version": p2["conversation_version"]},
        headers={"If-Match": f'"{p2["expected_version"]}"'},
        key=dec_key,
    )
    assert mismatch.status_code == 409
    assert mismatch.json()["error"]["code"] == "idempotency_mismatch"


def test_e03_race_e05_expiry_e07_price_change_and_e09_bare_yes_decline(assistant_env):
    env, data, tomorrow = assistant_env
    clinic_a = data["clinic_a"]
    branch_a1 = data["branch_a1"]
    a1_ahmed1 = data["a1_ahmed1"]

    slots = fetch_slots(env, a1_ahmed1, tomorrow)
    assert len(slots) >= 3

    conv_p = env.call(
        "POST", f"/clinics/{clinic_a}/conversations", "patient_p", data={"branch_id": branch_a1, "locale": "en-EG"}
    ).json()["conversation"]
    cid, ver = conv_p["id"], conv_p["version"]

    # E09: Bare YES with no pending proposal causes ZERO writes!
    bare_yes = env.call(
        "POST",
        f"/clinics/{clinic_a}/conversations/{cid}/messages",
        "patient_p",
        data={"body": "YES", "client_ref": "e09-bare"},
        headers={"If-Match": f'"{ver}"'},
        key=f"e09-bare-{uuid4().hex}",
    )
    assert bare_yes.status_code == 200
    assert bare_yes.json()["intent"] == "no_pending_action"
    ver = bare_yes.json()["conversation"]["version"]

    # E03: Stage assistant booking for slots[0] and race confirmation against manual Feature 009 booking by Patient Q!
    st = env.call(
        "POST",
        f"/clinics/{clinic_a}/conversations/{cid}/messages",
        "patient_p",
        data={"body": "Book this slot", "client_ref": "e03-stage", "selected_slot_id": slots[0]["id"]},
        headers={"If-Match": f'"{ver}"'},
        key=f"e03-stage-{uuid4().hex}",
    )
    assert st.status_code == 200, st.text
    act_race = st.json()["pending_action"]
    ver = st.json()["conversation"]["version"]

    def _assistant_confirm():
        return env.call(
            "POST",
            f"/clinics/{clinic_a}/branches/{branch_a1}/actions/{act_race['id']}/decision",
            "patient_p",
            data={"decision": "confirm", "conversation_version": act_race["conversation_version"]},
            headers={"If-Match": f'"{act_race["expected_version"]}"'},
            key=f"e03-ai-{uuid4().hex}",
        )

    def _manual_book():
        return env.call(
            "POST",
            a1_ahmed1["path"] + "/appointments",
            "patient_q",
            data=terms_from_slot(a1_ahmed1, slots[0]),
            key=f"e03-man-{uuid4().hex}",
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_assistant_confirm)
        f2 = pool.submit(_manual_book)
        r1, r2 = f1.result(), f2.result()

    statuses = sorted([r1.status_code, r2.status_code])
    assert statuses in ([200, 409], [201, 409]), (r1.status_code, r1.text, r2.status_code, r2.text)

    # Refresh conversation version after race
    ver = env.call("GET", f"/clinics/{clinic_a}/conversations/{cid}", "patient_p").json()["conversation"]["version"]

    # E05: Stage proposal on slots[1], expire it past 5 minutes, verify 410 expired and ZERO writes!
    st_exp = env.call(
        "POST",
        f"/clinics/{clinic_a}/conversations/{cid}/messages",
        "patient_p",
        data={"body": "Book this slot", "client_ref": "e05-stage", "selected_slot_id": slots[1]["id"]},
        headers={"If-Match": f'"{ver}"'},
        key=f"e05-stage-{uuid4().hex}",
    )
    assert st_exp.status_code == 200
    act_exp = st_exp.json()["pending_action"]
    ver = st_exp.json()["conversation"]["version"]

    with env.db.writer.begin() as db:
        db.execute(
            text("UPDATE pending_actions SET expires_at = clock_timestamp() - interval '1 second' WHERE id = :aid"),
            {"aid": act_exp["id"]},
        )

    exp_res = env.call(
        "POST",
        f"/clinics/{clinic_a}/branches/{branch_a1}/actions/{act_exp['id']}/decision",
        "patient_p",
        data={"decision": "confirm", "conversation_version": act_exp["conversation_version"]},
        headers={"If-Match": f'"{act_exp["expected_version"]}"'},
        key=f"e05-conf-{uuid4().hex}",
    )
    assert exp_res.status_code == 410, exp_res.text

    # E07: Stage proposal on slots[2], then reprice service before confirmation -> 409 terms_changed!
    st_price = env.call(
        "POST",
        f"/clinics/{clinic_a}/conversations/{cid}/messages",
        "patient_p",
        data={"body": "Book this slot", "client_ref": "e07-stage", "selected_slot_id": slots[2]["id"]},
        headers={"If-Match": f'"{ver}"'},
        key=f"e07-stage-{uuid4().hex}",
    )
    assert st_price.status_code == 200
    act_price = st_price.json()["pending_action"]

    reprice = env.call(
        "POST",
        a1_ahmed1["path"] + "/prices",
        "founder",
        data={
            "service_id": a1_ahmed1["service"],
            "amount_minor": 27500,
            "valid_from": (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat(),
        },
    )
    assert reprice.status_code == 201, reprice.text

    drift = env.call(
        "POST",
        f"/clinics/{clinic_a}/branches/{branch_a1}/actions/{act_price['id']}/decision",
        "patient_p",
        data={"decision": "confirm", "conversation_version": act_price["conversation_version"]},
        headers={"If-Match": f'"{act_price["expected_version"]}"'},
        key=f"e07-conf-{uuid4().hex}",
    )
    assert drift.status_code == 409, drift.text
    assert drift.json()["error"]["code"] == "terms_changed"
    assert drift.json()["current_terms"]["amount_minor"] == 27500

    # E05 session revocation: stage new proposal, revoke session -> confirmation denied 401!
    ver = env.call("GET", f"/clinics/{clinic_a}/conversations/{cid}", "patient_p").json()["conversation"]["version"]
    st_rev = env.call(
        "POST",
        f"/clinics/{clinic_a}/conversations/{cid}/messages",
        "patient_p",
        data={"body": "Book this slot", "client_ref": "e05-rev", "selected_slot_id": slots[2]["id"]},
        headers={"If-Match": f'"{ver}"'},
        key=f"e05-rev-{uuid4().hex}",
    )
    assert st_rev.status_code == 200
    act_rev = st_rev.json()["pending_action"]
    with env.db.writer.begin() as db:
        db.execute(
            text("UPDATE sessions SET revoked_at = clock_timestamp() WHERE token_digest = :dig"),
            {"dig": token_digest(env.actors["patient_p"].token)},
        )
    rev_res = env.call(
        "POST",
        f"/clinics/{clinic_a}/branches/{branch_a1}/actions/{act_rev['id']}/decision",
        "patient_p",
        data={"decision": "confirm", "conversation_version": act_rev["conversation_version"]},
        headers={"If-Match": f'"{act_rev["expected_version"]}"'},
        key=f"e05-rev-conf-{uuid4().hex}",
    )
    assert rev_res.status_code == 401
