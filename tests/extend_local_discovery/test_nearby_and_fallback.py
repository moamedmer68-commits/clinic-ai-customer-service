"""US1 & SC-002 tests: ephemeral nearby distance, refused location fallback, and zero coordinate retention."""

import logging

from sqlalchemy import text

from tests.extend_local_discovery.conftest import seed_two_branch_network


def test_refused_location_falls_back_to_manual_area_with_same_eligible_practices(local_discovery_env):
    env, web = local_discovery_env
    seeded = seed_two_branch_network(env)

    # Visitor refuses geolocation and chooses Cairo / Maadi manually.
    fallback = web.post(
        "/api/v1/directory/nearby",
        json={"location_consent": False, "governorate": "cairo", "area": "cairo-maadi"},
        headers={"Accept-Language": "ar-EG"},
    )
    assert fallback.status_code == 200, fallback.text
    assert fallback.headers["cache-control"] == "no-store"
    assert fallback.headers["content-language"] == "ar-EG"
    body = fallback.json()
    assert body["mode"] == "manual_area"
    assert body["location_retained"] is False
    assert body["ratings_available"] is False
    assert [item["id"] for item in body["items"]] == [seeded["svc_maadi"]]
    assert body["items"][0]["distance_km"] is None

    # Manual local-doctors endpoint returns the exact same eligible practice.
    manual = web.get(
        "/api/v1/directory/local-doctors",
        params={"governorate": "cairo", "area": "cairo-maadi"},
        headers={"Accept-Language": "en-EG"},
    )
    assert manual.status_code == 200, manual.text
    assert [item["id"] for item in manual.json()["items"]] == [seeded["svc_maadi"]]

    # Ephemeral proximity with explicit consent returns Maadi first with Haversine distance.
    nearby = web.post(
        "/api/v1/directory/nearby",
        json={"location_consent": True, "lat": 29.9610, "lon": 31.2575, "radius_km": 4.0},
    )
    assert nearby.status_code == 200, nearby.text
    nearby_body = nearby.json()
    assert nearby_body["mode"] == "nearby"
    assert nearby_body["location_retained"] is False
    assert [item["id"] for item in nearby_body["items"]] == [seeded["svc_maadi"]]
    assert 0.0 <= nearby_body["items"][0]["distance_km"] <= 1.0

    # Expanding radius to 20 km brings Dokki & Nasr City in distance order.
    wide = web.post(
        "/api/v1/directory/nearby",
        json={"location_consent": True, "lat": 29.9610, "lon": 31.2575, "radius_km": 20.0},
    )
    assert wide.status_code == 200
    distances = [item["distance_km"] for item in wide.json()["items"]]
    assert len(distances) == 3
    assert distances == sorted(distances)

    # Sending coordinates while location_consent=false is refused with 422 consent_required.
    denied = web.post(
        "/api/v1/directory/nearby",
        json={"location_consent": False, "lat": 29.9610, "lon": 31.2575, "radius_km": 5.0},
    )
    assert denied.status_code == 422
    assert denied.json()["error"]["code"] == "consent_required"

    # Unpublishing Clinic A immediately hides its practices from nearby and manual search.
    hide = env.call("POST", f"/admin/clinics/{seeded['clinic_a']}/status", "super_admin", data={
        "action": "disable_publish", "reason_code": "review",
    })
    assert hide.status_code == 200
    after_hide = web.post(
        "/api/v1/directory/nearby",
        json={"location_consent": True, "lat": 29.9610, "lon": 31.2575, "radius_km": 20.0},
    )
    assert [item["id"] for item in after_hide.json()["items"]] == [seeded["svc_dokki"]]


def test_twenty_allowed_denied_and_interrupted_searches_retain_zero_precise_coordinates(local_discovery_env, caplog):
    env, web = local_discovery_env
    seed_two_branch_network(env)

    # Unique high-precision synthetic visitor coordinates that must NEVER appear in DB or logs.
    sentinels = [
        (29.961234, 31.257891),
        (30.044567, 31.235678),
        (30.056789, 31.331234),
        (29.978901, 31.268901),
        (30.012345, 31.209876),
    ]

    with caplog.at_level(logging.DEBUG):
        # 1..5: Allowed consented nearby searches
        for lat, lon in sentinels:
            r = web.post(
                "/api/v1/directory/nearby",
                json={"location_consent": True, "lat": lat, "lon": lon, "radius_km": 15.0},
            )
            assert r.status_code == 200
            assert r.json()["location_retained"] is False

        # 6..10: Denied searches sending coordinates without consent
        for lat, lon in sentinels:
            r = web.post(
                "/api/v1/directory/nearby",
                json={"location_consent": False, "lat": lat, "lon": lon, "radius_km": 5.0},
            )
            assert r.status_code == 422
            assert r.json()["error"]["code"] == "consent_required"

        # 11..15: Refused / revoked-while-loading fallback searches (omitted coordinates)
        for gov, area in (
            ("cairo", "cairo-maadi"),
            ("cairo", "cairo-nasr"),
            ("giza", "giza-dokki"),
            ("cairo", ""),
            ("", ""),
        ):
            r = web.post(
                "/api/v1/directory/nearby",
                json={"location_consent": False, "governorate": gov, "area": area},
            )
            assert r.status_code == 200
            assert r.json()["mode"] == "manual_area"

        # 16..20: Interrupted/malformed/repeated searches (paired coord error, out-of-range, manual retry)
        assert web.post("/api/v1/directory/nearby", json={"location_consent": True, "lat": 29.961234}).status_code == 422
        assert web.post("/api/v1/directory/nearby", json={"location_consent": True, "lat": 95.123456, "lon": 31.257891}).status_code == 422
        assert web.post("/api/v1/directory/nearby", json={"location_consent": True, "governorate": "cairo"}).status_code == 200
        assert web.get("/api/v1/directory/local-doctors", params={"governorate": "cairo"}).status_code == 200
        assert web.get("/api/v1/directory/local-doctors", params={"governorate": "giza"}).status_code == 200

    # Assert zero visitor coordinates appear in application logs.
    log_text = "\n".join(record.getMessage() for record in caplog.records)
    for lat, lon in sentinels:
        assert f"{lat:.6f}" not in log_text
        assert f"{lon:.6f}" not in log_text

    # Assert local_discovery_audit has recorded decisions and holds ZERO coordinate columns/values.
    with env.db.writer.begin() as db:
        cols = db.scalars(text("""
            SELECT column_name FROM information_schema.columns
            WHERE table_schema = current_schema() AND table_name = 'local_discovery_audit'
        """)).all()
        assert "lat" not in cols and "lon" not in cols
        audit_count = db.scalar(text("SELECT count(*) FROM local_discovery_audit"))
        assert audit_count >= 15
        rows_text = str(db.execute(text("SELECT action, result, reason_code, request_id FROM local_discovery_audit")).all())
        for lat, lon in sentinels:
            assert f"{lat:.6f}" not in rows_text
            assert f"{lon:.6f}" not in rows_text
