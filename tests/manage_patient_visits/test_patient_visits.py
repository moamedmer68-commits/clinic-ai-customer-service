"""PostgreSQL 16 integration tests for Feature 010 US1, US2 and US3 patient visits & account isolation."""

from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from clinic_platform.identity.sessions import SESSION_COOKIE
from tests.reserve_and_move_visits.conftest import fetch_slots, terms_from_slot
from tests.secure_account_lifecycle.conftest import TRUSTED_ORIGIN


def test_us1_guest_selection_register_profile_complete_and_live_fee_recheck(patient_portal_env):
    env, branches, day1, _ = patient_portal_env
    alpha = branches[0]

    # Guest views public slots without authentication.
    guest_slots = fetch_slots(env, alpha, day1)
    assert len(guest_slots) >= 2
    chosen = guest_slots[0]
    assert chosen["amount_minor"] == 30000

    # Guest registers as a new patient via Feature 003 /api/v1/auth/register.
    with TestClient(env.app, base_url=TRUSTED_ORIGIN) as client:
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "display_name": "نور حسام",
                "email": "nour.hossam@example.invalid",
                "password": "CareDesk-Patient-2026!",
                "phone": "+201001234567",
                "locale": "ar-EG",
                "accept_terms": True,
                "policy_version": "v1",
            },
            headers={"Accept-Language": "ar-EG"},
        )
        assert reg.status_code == 201, reg.text
        csrf = reg.json()["csrf_token"]
        session_cookie = reg.cookies.get(SESSION_COOKIE)
        assert session_cookie

        # Complete optional profile field via GET/PATCH /api/v1/me with If-Match (P03).
        me_get = client.get("/api/v1/me")
        assert me_get.status_code == 200
        etag = me_get.headers["ETag"]
        me_patch = client.patch(
            "/api/v1/me",
            json={"display_name": "نور حسام علي", "locale": "ar-EG"},
            headers={"If-Match": etag, "X-CSRF-Token": csrf, "Origin": TRUSTED_ORIGIN},
        )
        assert me_patch.status_code == 200, me_patch.text
        assert me_patch.json()["user"]["display_name"] == "نور حسام علي"

        # Stale If-Match rejected with 412.
        stale_patch = client.patch(
            "/api/v1/me",
            json={"display_name": "Stale"},
            headers={"If-Match": etag, "X-CSRF-Token": csrf, "Origin": TRUSTED_ORIGIN},
        )
        assert stale_patch.status_code == 412

        # Clinic updates fee while guest was signing in; stale guest fee must be rejected with fresh current_terms.
        bump = env.call("POST", alpha["path"] + "/prices", alpha["owner"], data={
            "service_id": alpha["service"],
            "amount_minor": 34000,
            "valid_from": (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat(),
        })
        assert bump.status_code == 201, bump.text

        stale_book = client.post(
            "/api/v1" + alpha["path"] + "/appointments",
            json=terms_from_slot(alpha, chosen),
            headers={
                "Idempotency-Key": "us1-stale-fee",
                "X-CSRF-Token": csrf,
                "Origin": TRUSTED_ORIGIN,
                "Accept-Language": "ar-EG",
            },
        )
        assert stale_book.status_code == 409, stale_book.text
        body = stale_book.json()
        assert body["error"]["code"] == "terms_changed"
        assert body["current_terms"]["amount_minor"] == 34000

        # Patient re-reviews refreshed live terms and commits once.
        fresh_slots = fetch_slots(env, alpha, day1)
        refreshed = next(s for s in fresh_slots if s["id"] == chosen["id"])
        assert refreshed["amount_minor"] == 34000
        ok_book = client.post(
            "/api/v1" + alpha["path"] + "/appointments",
            json=terms_from_slot(alpha, refreshed),
            headers={
                "Idempotency-Key": "us1-fresh-fee",
                "X-CSRF-Token": csrf,
                "Origin": TRUSTED_ORIGIN,
                "Accept-Language": "ar-EG",
            },
        )
        assert ok_book.status_code == 201, ok_book.text
        receipt = ok_book.json()["receipt"]
        assert receipt["amount_minor"] == 34000
        assert receipt["status"] == "confirmed"

        # Reopening /api/v1/me/appointments shows the committed visit once.
        mine = client.get("/api/v1/me/appointments?bucket=upcoming")
        assert mine.status_code == 200, mine.text
        items = mine.json()["items"]
        assert len(items) == 1
        assert items[0]["public_reference"] == receipt["public_reference"]
        assert items[0]["amount_minor"] == 34000
        assert items[0]["bucket"] == "upcoming"


def test_us2_upcoming_past_filtering_cursor_pagination_and_provisional_exclusion(patient_portal_env):
    env, branches, day1, day2 = patient_portal_env
    alpha, beta = branches[0], branches[1]
    slots_a = fetch_slots(env, alpha, day1)
    slots_b = fetch_slots(env, beta, day2)

    # Patient A commits 2 upcoming visits across Clinic A and Clinic B, plus 1 cancelled visit (past bucket).
    r1 = env.call("POST", alpha["path"] + "/appointments", "patient_a",
                  data=terms_from_slot(alpha, slots_a[0]), headers={"Idempotency-Key": "pa-1"})
    assert r1.status_code == 201, r1.text
    appt_1 = r1.json()["receipt"]

    # Replay same idempotency key after simulated timeout produces identical single reference.
    r1_replay = env.call("POST", alpha["path"] + "/appointments", "patient_a",
                         data=terms_from_slot(alpha, slots_a[0]), headers={"Idempotency-Key": "pa-1"})
    assert r1_replay.status_code == 200
    assert r1_replay.json()["receipt"]["public_reference"] == appt_1["public_reference"]

    r2 = env.call("POST", beta["path"] + "/appointments", "patient_a",
                  data=terms_from_slot(beta, slots_b[0]), headers={"Idempotency-Key": "pa-2"})
    assert r2.status_code == 201, r2.text
    appt_2 = r2.json()["receipt"]

    r3 = env.call("POST", alpha["path"] + "/appointments", "patient_a",
                  data=terms_from_slot(alpha, slots_a[1]), headers={"Idempotency-Key": "pa-3"})
    assert r3.status_code == 201, r3.text
    appt_3 = r3.json()["receipt"]
    cancel = env.call(
        "POST",
        f"{alpha['path']}/appointments/{appt_3['id']}/cancel",
        "patient_a",
        data={"reason_code": "patient_change", "expected_policy_version": appt_3["policy_version"]},
        headers={"Idempotency-Key": "pa-3-cancel", "If-Match": f'"{appt_3["version"]}"'},
    )
    assert cancel.status_code == 200, cancel.text

    # Receptionist registers a provisional walk-in patient (unlinked to patient_a's user_id) and books a slot.
    prov = env.call("POST", alpha["path"] + "/patients", "receptionist_a",
                    data={"display_name": "أحمد طارق", "phone": "+201119998877"},
                    headers={"Idempotency-Key": "walkin-reg-1"})
    assert prov.status_code == 201, prov.text
    cp_id = prov.json()["receipt"]["id"]
    walkin = env.call("POST", alpha["path"] + "/appointments", "receptionist_a",
                      data=terms_from_slot(alpha, slots_a[2], source="walk_in", clinic_patient_id=cp_id),
                      headers={"Idempotency-Key": "walkin-book-1"})
    assert walkin.status_code == 201, walkin.text

    # Patient B books their own visit (must NEVER appear in Patient A's listing).
    pb = env.call("POST", beta["path"] + "/appointments", "patient_b",
                  data=terms_from_slot(beta, slots_b[1]), headers={"Idempotency-Key": "pb-1"})
    assert pb.status_code == 201, pb.text

    # Paginate Patient A's upcoming visits with limit=1 (ascending by starts_at).
    p1 = env.call("GET", "/me/appointments?bucket=upcoming&limit=1", "patient_a")
    assert p1.status_code == 200, p1.text
    d1 = p1.json()
    assert len(d1["items"]) == 1
    assert d1["items"][0]["id"] == appt_1["id"]
    assert d1["next_cursor"]

    p2 = env.call("GET", "/me/appointments?" + urlencode({"bucket": "upcoming", "limit": 1, "cursor": d1["next_cursor"]}), "patient_a")
    assert p2.status_code == 200, p2.text
    d2 = p2.json()
    assert len(d2["items"]) == 1
    assert d2["items"][0]["id"] == appt_2["id"]
    assert d2["next_cursor"] is None

    # Past bucket contains ONLY Patient A's cancelled visit (immutable original fee preserved, provisional & foreign excluded).
    past = env.call("GET", "/me/appointments?bucket=past", "patient_a")
    assert past.status_code == 200, past.text
    past_items = past.json()["items"]
    assert [row["id"] for row in past_items] == [appt_3["id"]]
    assert past_items[0]["bucket"] == "past"
    assert past_items[0]["status"] == "cancelled"
    assert past_items[0]["amount_minor"] == 30000
    assert past_items[0]["permitted_actions"] == []

    # Clinic filter narrows to Clinic B only.
    filtered = env.call("GET", f"/me/appointments?bucket=all&clinic_id={beta['clinic']}", "patient_a")
    assert filtered.status_code == 200
    assert [row["id"] for row in filtered.json()["items"]] == [appt_2["id"]]


def test_us3_account_switch_foreign_visit_and_cursor_isolation(patient_portal_env):
    env, branches, day1, _ = patient_portal_env
    alpha = branches[0]
    slots = fetch_slots(env, alpha, day1)

    r1 = env.call("POST", alpha["path"] + "/appointments", "patient_a",
                  data=terms_from_slot(alpha, slots[0]), headers={"Idempotency-Key": "iso-1"})
    assert r1.status_code == 201
    appt_a = r1.json()["receipt"]

    r2 = env.call("POST", alpha["path"] + "/appointments", "patient_a",
                  data=terms_from_slot(alpha, slots[1]), headers={"Idempotency-Key": "iso-2"})
    assert r2.status_code == 201

    page_a = env.call("GET", "/me/appointments?bucket=upcoming&limit=1", "patient_a")
    assert page_a.status_code == 200
    cursor_a = page_a.json()["next_cursor"]
    assert cursor_a

    # Patient B opens Patient A's detail link -> indistinguishable 404 with zero foreign info.
    foreign_detail = env.call("GET", f"/visits/{appt_a['id']}", "patient_b")
    assert foreign_detail.status_code == 404
    assert appt_a["public_reference"] not in foreign_detail.text

    # Patient B opens /me/appointments -> sees zero of Patient A's history.
    list_b = env.call("GET", "/me/appointments?bucket=all", "patient_b")
    assert list_b.status_code == 200
    assert list_b.json()["items"] == []

    # Patient B replaying Patient A's opaque cursor is rejected (422).
    bad_cursor = env.call("GET", "/me/appointments?" + urlencode({"bucket": "upcoming", "limit": 1, "cursor": cursor_a}), "patient_b")
    assert bad_cursor.status_code == 422

    # Patient A reusing cursor with different filter (bucket=past) is rejected (422).
    wrong_filter = env.call("GET", "/me/appointments?" + urlencode({"bucket": "past", "limit": 1, "cursor": cursor_a}), "patient_a")
    assert wrong_filter.status_code == 422

    # Staff actor denied 403 on patient-only /me/appointments, unauthenticated denied 401.
    assert env.call("GET", "/me/appointments", "receptionist_a").status_code == 403
    assert env.call("GET", "/me/appointments").status_code == 401

    # Expired hold transitions visually to past/expired in /me/appointments.
    hold = env.call("POST", alpha["path"] + "/holds", "patient_b",
                    data=terms_from_slot(alpha, slots[2]), headers={"Idempotency-Key": "iso-hold"})
    assert hold.status_code == 201
    hold_id = hold.json()["receipt"]["id"]
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE appointments SET hold_expires_at = clock_timestamp() - interval '1 minute' WHERE id = :id"), {"id": hold_id})
    expired_list = env.call("GET", "/me/appointments?bucket=past", "patient_b")
    assert expired_list.status_code == 200
    assert [row["id"] for row in expired_list.json()["items"]] == [hold_id]
    assert expired_list.json()["items"][0]["current_status"] == "expired"
    assert expired_list.json()["items"][0]["permitted_actions"] == []


def test_cursor_decoder_handles_dot_bytes_in_hmac_signature():
    import base64
    from uuid import UUID, uuid4
    from clinic_platform.patient_portal.service import PatientPortalService

    svc = PatientPortalService(None, frozenset(), cursor_secret=b"0" * 32)  # type: ignore[arg-type]
    dot_hits = 0
    for index in range(200):
        appt_id = str(uuid4())
        cursor = svc._encode_cursor("actor-1", "filter-1", f"2026-12-31T10:00:{index % 60:02d}+02:00", appt_id)
        if b"." in base64.urlsafe_b64decode(cursor)[-32:]:
            dot_hits += 1
        _, decoded_id = svc._decode_cursor(cursor, "actor-1", "filter-1")
        assert decoded_id == UUID(appt_id)
    assert dot_hits > 0

