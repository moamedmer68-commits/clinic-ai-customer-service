from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from tests.secure_account_lifecycle.conftest import migrate
from tests.verify_clinic_directory.test_offerings_preview import _setup_approved_clinic, _setup_verified_doctor


def _offer(env, clinic, branch, actor, owner, doctor, amount=None, kind="new_visit"):
    env.seed_clinic_role(actor, clinic, "doctor", branch)
    now = datetime.now(timezone.utc)
    scope = f"/clinics/{clinic}/branches/{branch}"
    assignment = env.call("POST", f"{scope}/assignments", owner, data={
        "doctor_id": doctor, "active_from": (now - timedelta(days=2)).date().isoformat(),
    })
    assert assignment.status_code == 201, assignment.text
    response = env.call("POST", f"{scope}/services", owner, data={
        "doctor_branch_id": assignment.json()["id"], "consultation_type_code": kind,
        "labels": {"ar": "كشف", "en": "Visit"}, "minutes": 30,
    })
    assert response.status_code == 201, response.text
    service = response.json()["service_id"]
    if amount is not None:
        price = env.call("POST", f"{scope}/prices", owner, data={
            "service_id": service, "amount_minor": amount, "currency": "EGP",
            "valid_from": (now - timedelta(hours=1)).isoformat(),
        })
        assert price.status_code == 201, price.text
    return service


def test_catalog_uses_006_publication_and_hides_unpublished_facts(catalog_env):
    env, web = catalog_env
    a, a_branch = _setup_approved_clinic(env, "founder", "catalog-alpha", "عيادة ألفا", "Catalog Alpha", "alpha")
    b, b_branch = _setup_approved_clinic(env, "owner_b", "catalog-beta", "عيادة بيتا", "Catalog Beta", "beta")
    first = _setup_verified_doctor(env, "doctor_1", "سارة منصور", "Sara Mansour", "EMS-701")
    second = _setup_verified_doctor(env, "doctor_2", "سارة منصور", "Sara Mansour", "EMS-702")
    service_a = _offer(env, a, a_branch, "doctor_1", "founder", first, 47000)
    service_b = _offer(env, b, b_branch, "doctor_2", "owner_b", second, 49000)
    with env.db.writer.begin() as db:
        db.execute(text("""
            UPDATE clinics SET public_profile=jsonb_build_object('private', 'UNPUBLISHED-SENTINEL') WHERE id=:a
        """), {"a": a})
        db.execute(text("UPDATE doctors SET aliases=ARRAY['unapproved alias'] WHERE id=:doctor"), {"doctor": first})
    catalog = "/api/v1/directory"
    response = web.get(f"{catalog}/doctors", params={"q": "ساره منصور", "governorate": "cairo"}, headers={"Accept-Language": "ar-EG"})
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    items = response.json()["items"]
    assert {item["id"] for item in items} == {service_a, service_b}
    assert not any(key in response.text for key in ("EMS-701", "UNPUBLISHED-SENTINEL", "photo_key", "membership_id", "assignment_id"))
    assert not web.get(f"{catalog}/doctors", params={"q": "unapproved alias"}).json()["items"]
    disabled_date = web.get(f"{catalog}/doctors", params={"date": "2030-01-01"}, headers={"Accept-Language": "ar-EG"})
    assert disabled_date.status_code == 503 and disabled_date.json()["error"]["code"] == "availability_unavailable"
    assert disabled_date.headers["content-language"] == "ar-EG"
    invalid = web.get(f"{catalog}/doctors", params={"q": "private search", "max_fee": "invalid"})
    assert invalid.status_code == 422 and "private search" not in invalid.text
    assert web.get(f"{catalog}/doctors/{first}").json()["offerings"][0]["id"] == service_a
    assert web.get(f"{catalog}/clinics/catalog-alpha").json()["id"] == a
    assert web.get(f"{catalog}/areas").json()["items"][0]["governorate"] == "cairo"
    assert web.get(f"{catalog}/governorates").json()["items"][0]["code"] == "cairo"

    comparison = web.get(f"{catalog}/doctors", params={"compare": f"{service_a},{service_b}"}).json()
    assert comparison["comparable"] and comparison["omitted"] == 0

    cursor = web.get(f"{catalog}/doctors", params={"limit": 1}).json()["next_cursor"]
    response = env.call("POST", f"/admin/clinics/{a}/status", "super_admin", data={
        "action": "disable_publish", "reason_code": "review",
    })
    assert response.status_code == 200
    assert web.get(f"{catalog}/doctors", params={"cursor": cursor, "limit": 1}).status_code == 409
    assert web.get(f"{catalog}/doctors", params={"limit": 1}).json()["items"][0]["id"] == service_b
    hidden = web.get(f"{catalog}/clinics/catalog-alpha")
    missing = web.get(f"{catalog}/clinics/{uuid4()}")
    assert hidden.status_code == missing.status_code == 404
    assert hidden.json()["error"] == missing.json()["error"]
    assert web.get(f"{catalog}/doctors/{first}").status_code == 404
    compare = web.get(f"{catalog}/doctors", params={"compare": f"{service_a},{service_b}"}).json()
    assert compare["omitted"] == 1 and compare["items"][0]["id"] == service_b and not compare["comparable"]

    # Losing the last effective fee withdraws the offer without leaking its former details.
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE pricing SET valid_until=statement_timestamp() WHERE service_id=:service"), {"service": service_b})
    assert web.get(f"{catalog}/doctors").json()["items"] == []


def test_runtime_has_no_direct_grants_and_additive_revision_is_reversible(catalog_env):
    env, web = catalog_env
    with env.db.runtime.begin() as db:
        assert db.scalars(text("SELECT catalog_current_previews()")).all() == []
    for table in ("doctors", "files", "pricing", "verifications"):
        with pytest.raises(DBAPIError), env.db.runtime.begin() as db:
            db.execute(text(f"SELECT * FROM {table}"))
    migrate(env.db, "downgrade", "004_verify_clinic_directory")
    assert web.get("/api/v1/directory/doctors").status_code == 503
    migrate(env.db, "upgrade", "005_discover_providers")
    assert web.get("/api/v1/directory/doctors").status_code == 200
