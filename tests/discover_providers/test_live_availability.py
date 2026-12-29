"""T025 integration tests: live Feature 008 availability adapter wired into Feature 007 discovery."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
import pytest

from tests.publish_doctor_inventory.test_publication import hours
from tests.secure_account_lifecycle.conftest import TRUSTED_ORIGIN, migrate
from tests.verify_clinic_directory.test_offerings_preview import _setup_approved_clinic, _setup_verified_doctor


@pytest.fixture
def live_catalog_env(monkeypatch, request):
    monkeypatch.setenv("PROVIDER_DISCOVERY_ENABLED", "true")
    monkeypatch.setenv("DOCTOR_INVENTORY_ENABLED", "true")
    monkeypatch.delenv("PROVIDER_DISCOVERY_APPROVED_ALIASES", raising=False)
    env = request.getfixturevalue("directory_env")
    migrate(env.db, "upgrade", "006_publish_doctor_inventory")
    assert env.app.state.doctor_inventory is not None
    assert env.app.state.provider_catalog is not None
    assert env.app.state.provider_catalog.date_enabled is True
    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo("Africa/Cairo")).date()
    clinic_a, branch_a = _setup_approved_clinic(env, "founder", "live-alpha", "عيادة ألفا الحية", "Live Alpha Clinic", "alpha")
    clinic_b, branch_b = _setup_approved_clinic(env, "owner_b", "live-beta", "عيادة بيتا الحية", "Live Beta Clinic", "beta")
    doc_a = _setup_verified_doctor(env, "doctor_1", "د. سارة منصور", "Dr. Sara Mansour", "EMS-901")
    doc_b = _setup_verified_doctor(env, "doctor_2", "د. كريم حسن", "Dr. Karim Hassan", "EMS-902")
    branches = []
    for clinic, branch, owner, doctor_actor, doctor_id, amount in [
        (clinic_a, branch_a, "founder", "doctor_1", doc_a, 35000),
        (clinic_b, branch_b, "owner_b", "doctor_2", doc_b, 42000),
    ]:
        scope = f"/clinics/{clinic}/branches/{branch}"
        env.seed_clinic_role(doctor_actor, clinic, "doctor", branch)
        assignment = env.call("POST", scope + "/assignments", owner, data={
            "doctor_id": doctor_id, "active_from": (today - timedelta(days=1)).isoformat(),
        })
        assert assignment.status_code == 201, assignment.text
        assignment_id = assignment.json()["id"]
        service = env.call("POST", scope + "/services", owner, data={
            "doctor_branch_id": assignment_id, "consultation_type_code": "new_visit",
            "minutes": 30, "labels": {"ar": "كشف جديد", "en": "First visit"},
        })
        assert service.status_code == 201, service.text
        service_id = service.json()["service_id"]
        price = env.call("POST", scope + "/prices", owner, data={
            "service_id": service_id, "amount_minor": amount, "valid_from": (now - timedelta(days=1)).isoformat(),
        })
        assert price.status_code == 201, price.text
        branches.append(dict(
            clinic=clinic, branch=branch, path=scope, owner=owner,
            doctor_id=doctor_id, assignment=assignment_id, service=service_id,
        ))
    web = TestClient(env.app, base_url=TRUSTED_ORIGIN)
    yield env, web, branches, today + timedelta(days=1)


def test_live_008_adapter_enables_date_filtering_earliest_sort_and_closure_withdrawal(live_catalog_env):
    env, web, (alpha, beta), day1 = live_catalog_env
    day2 = day1 + timedelta(days=1)

    # Publish Alpha on day2 (09:00-10:00) and Beta on day1 (10:00-11:00).
    res_a = env.call("PUT", alpha["path"] + "/hours", alpha["owner"],
                     data=hours(alpha, day2, opens="09:00", closes="10:00"), headers={"If-Match": '"1"'})
    assert res_a.status_code == 200, res_a.text
    res_b = env.call("PUT", beta["path"] + "/hours", beta["owner"],
                     data=hours(beta, day1, opens="10:00", closes="11:00"), headers={"If-Match": '"1"'})
    assert res_b.status_code == 200, res_b.text

    # Sort by earliest puts Beta (day1) ahead of Alpha (day2), with Cairo ISO offsets.
    earliest = web.get("/api/v1/directory/doctors", params={"sort": "earliest"}, headers={"Accept-Language": "en-EG"})
    assert earliest.status_code == 200, earliest.text
    body = earliest.json()
    assert body["date_enabled"] is True
    assert [row["id"] for row in body["items"]] == [beta["service"], alpha["service"]]
    assert body["items"][0]["next_time"].startswith(f"{day1.isoformat()}T10:00:00+0")
    assert body["items"][1]["next_time"].startswith(f"{day2.isoformat()}T09:00:00+0")

    # Date filter for day1 returns ONLY Beta; day2 returns ONLY Alpha.
    only_day1 = web.get("/api/v1/directory/doctors", params={"date": day1.isoformat()})
    assert only_day1.status_code == 200 and [row["id"] for row in only_day1.json()["items"]] == [beta["service"]]

    only_day2 = web.get("/api/v1/directory/doctors", params={"date": day2.isoformat()})
    assert only_day2.status_code == 200 and [row["id"] for row in only_day2.json()["items"]] == [alpha["service"]]

    # Half-open interval [day1, day2 + 1) paginates with earliest order and cursor binding.
    page1 = web.get("/api/v1/directory/doctors", params={
        "date_from": day1.isoformat(), "date_until": (day2 + timedelta(days=1)).isoformat(),
        "sort": "earliest", "limit": 1,
    })
    assert page1.status_code == 200
    assert page1.json()["items"][0]["id"] == beta["service"]
    cursor = page1.json()["next_cursor"]
    assert cursor
    page2 = web.get("/api/v1/directory/doctors", params={
        "date_from": day1.isoformat(), "date_until": (day2 + timedelta(days=1)).isoformat(),
        "sort": "earliest", "limit": 1, "cursor": cursor,
    })
    assert page2.status_code == 200 and page2.json()["items"][0]["id"] == alpha["service"]

    # Feature 008 emergency closure on Beta withdraws Beta from day1 immediately.
    closure = {
        "kind": "emergency", "reason_code": "operational_closure",
        "starts_local": f"{day1.isoformat()}T09:00", "ends_local": f"{day1.isoformat()}T12:00",
    }
    preview = env.call("POST", beta["path"] + "/exceptions/preview", beta["owner"], data=closure)
    assert preview.status_code == 200, preview.text
    closed = env.call("POST", beta["path"] + "/exceptions", beta["owner"], headers={"If-Match": '"2"'},
                      data={**closure, "preview_id": preview.json()["preview_id"]})
    assert closed.status_code == 200, closed.text
    assert web.get("/api/v1/directory/doctors", params={"date": day1.isoformat()}).json()["items"] == []

    # Feature 006 X32 disable_publish on Alpha removes Alpha immediately too.
    disabled = env.call("POST", f"/admin/clinics/{alpha['clinic']}/status", "super_admin",
                        data={"action": "disable_publish", "reason_code": "review"})
    assert disabled.status_code == 200
    assert web.get("/api/v1/directory/doctors", params={"date": day2.isoformat()}).json()["items"] == []


def test_live_adapter_fails_closed_when_008_schema_is_unavailable(live_catalog_env):
    env, web, (alpha, _), day1 = live_catalog_env
    # Downgrade 006_publish_doctor_inventory (empty scheduling tables) -> SCH function absent.
    migrate(env.db, "downgrade", "005_discover_providers")
    # Date-filtered and earliest-sorted queries fail closed with 503 availability_unavailable.
    for params in ({"date": day1.isoformat()}, {"sort": "earliest"}):
        res = web.get("/api/v1/directory/doctors", params=params, headers={"Accept-Language": "ar-EG"})
        assert res.status_code == 503
        assert res.json()["error"]["code"] == "availability_unavailable"
        assert res.headers["content-language"] == "ar-EG"
    # Directory-only search continues working cleanly without next_time.
    directory_only = web.get("/api/v1/directory/doctors", headers={"Accept-Language": "en-EG"})
    assert directory_only.status_code == 200
    assert len(directory_only.json()["items"]) == 2
    assert all(item["next_time"] is None for item in directory_only.json()["items"])
    # Restore revision for clean teardown.
    migrate(env.db, "upgrade", "006_publish_doctor_inventory")
