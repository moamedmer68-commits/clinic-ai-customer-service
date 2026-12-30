"""US2, US3 & authority tests: branch insurance validity, non-overlapping periods, conditional reviews, 401/403/404."""

from datetime import datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import text

from tests.extend_local_discovery.conftest import seed_completed_visit_review, seed_two_branch_network


def test_branch_insurer_expiry_visit_date_and_non_overlapping_periods(local_discovery_env):
    env, web = local_discovery_env
    seeded = seed_two_branch_network(env)
    cairo_today = datetime.now(ZoneInfo("Africa/Cairo")).date()

    # Active insurers endpoint returns only active approved insurers (omits retired-payer).
    ins_resp = web.get("/api/v1/directory/insurers")
    assert ins_resp.status_code == 200
    assert [item["code"] for item in ins_resp.json()["items"]] == ["axa-eg", "nextcare-eg"]

    # Clinic A Branch 1 (Maadi): active NextCare agreement today through +30 days.
    maadi_ins = env.call(
        "POST",
        f"/clinics/{seeded['clinic_a']}/branches/{seeded['branch_maadi']}/insurance",
        "founder",
        data={
            "provider_code": "nextcare-eg",
            "valid_from": (cairo_today - timedelta(days=10)).isoformat(),
            "valid_until": (cairo_today + timedelta(days=30)).isoformat(),
            "terms": "Outpatient consultation card accepted; co-pay depends on individual policy.",
        },
    )
    assert maadi_ins.status_code == 201, maadi_ins.text
    maadi_agreement = maadi_ins.json()

    # Clinic A Branch 2 (Nasr City): EXPIRED NextCare agreement (ended yesterday in Africa/Cairo).
    nasr_ins = env.call(
        "POST",
        f"/clinics/{seeded['clinic_a']}/branches/{seeded['branch_nasr']}/insurance",
        "founder",
        data={
            "provider_code": "nextcare-eg",
            "valid_from": (cairo_today - timedelta(days=60)).isoformat(),
            "valid_until": (cairo_today - timedelta(days=1)).isoformat(),
            "terms": "Expired branch agreement.",
        },
    )
    assert nasr_ins.status_code == 201, nasr_ins.text

    # Filtering today by nextcare-eg returns ONLY Maadi (strictly excluding expired Nasr City branch).
    today_res = web.get(
        "/api/v1/directory/local-doctors",
        params={"insurance_code": "nextcare-eg"},
        headers={"Accept-Language": "en-EG"},
    )
    assert today_res.status_code == 200, today_res.text
    body = today_res.json()
    assert [item["id"] for item in body["items"]] == [seeded["svc_maadi"]]
    insurer_card = body["items"][0]["insurers"][0]
    assert insurer_card["code"] == "nextcare-eg"
    assert insurer_card["effective_from"] == (cairo_today - timedelta(days=10)).isoformat()
    assert insurer_card["effective_until"] == (cairo_today + timedelta(days=30)).isoformat()
    assert "does not guarantee individual policy coverage" in insurer_card["coverage_disclaimer"].lower()

    # Querying a historical visit_date (5 days ago) when Nasr City was still valid returns both branches.
    past_date = (cairo_today - timedelta(days=5)).isoformat()
    past_res = web.get(
        "/api/v1/directory/local-doctors",
        params={"insurance_code": "nextcare-eg", "visit_date": past_date},
    )
    assert past_res.status_code == 200
    assert {item["id"] for item in past_res.json()["items"]} == {seeded["svc_maadi"], seeded["svc_nasr"]}

    # Querying a future visit_date after Maadi expires (+45 days) returns zero matches.
    future_date = (cairo_today + timedelta(days=45)).isoformat()
    future_res = web.get(
        "/api/v1/directory/local-doctors",
        params={"insurance_code": "nextcare-eg", "visit_date": future_date},
    )
    assert future_res.status_code == 200
    assert future_res.json()["items"] == []

    # Overlapping period for the same (branch_id, provider_id) is rejected with 409 conflict.
    overlap = env.call(
        "POST",
        f"/clinics/{seeded['clinic_a']}/branches/{seeded['branch_maadi']}/insurance",
        "founder",
        data={
            "provider_code": "nextcare-eg",
            "valid_from": (cairo_today + timedelta(days=15)).isoformat(),
            "valid_until": (cairo_today + timedelta(days=90)).isoformat(),
            "terms": "Overlapping renewal.",
        },
    )
    assert overlap.status_code == 409, overlap.text
    assert overlap.json()["error"]["code"] == "conflict"

    # Ending the existing agreement early with If-Match succeeds, and a non-overlapping renewal succeeds.
    stale = env.call(
        "POST",
        f"/clinics/{seeded['clinic_a']}/branches/{seeded['branch_maadi']}/insurance",
        "founder",
        data={"branch_insurance_id": maadi_agreement["id"], "valid_until": cairo_today.isoformat()},
        headers={"If-Match": '"99"'},
    )
    assert stale.status_code == 412

    ended = env.call(
        "POST",
        f"/clinics/{seeded['clinic_a']}/branches/{seeded['branch_maadi']}/insurance",
        "founder",
        data={"branch_insurance_id": maadi_agreement["id"], "valid_until": cairo_today.isoformat()},
        headers={"If-Match": f'"{maadi_agreement["version"]}"'},
    )
    assert ended.status_code == 200, ended.text
    assert ended.json()["version"] == maadi_agreement["version"] + 1

    renewed = env.call(
        "POST",
        f"/clinics/{seeded['clinic_a']}/branches/{seeded['branch_maadi']}/insurance",
        "founder",
        data={
            "provider_code": "nextcare-eg",
            "valid_from": (cairo_today + timedelta(days=1)).isoformat(),
            "valid_until": (cairo_today + timedelta(days=60)).isoformat(),
            "terms": "Renewed non-overlapping agreement.",
        },
    )
    assert renewed.status_code == 201, renewed.text


def test_conditional_published_reviews_and_withdrawn_review_hides_rating_filter(local_discovery_env):
    env, web = local_discovery_env
    seeded = seed_two_branch_network(env)

    # Zero published reviews -> ratings_available is False and min_rating filter is refused (422).
    initial = web.get("/api/v1/directory/local-doctors")
    assert initial.status_code == 200
    assert initial.json()["ratings_available"] is False
    assert all(item["rating"] is None for item in initial.json()["items"])

    refused_rating = web.get("/api/v1/directory/local-doctors", params={"min_rating": "4"})
    assert refused_rating.status_code == 422
    assert refused_rating.json()["error"]["code"] == "ratings_unavailable"

    # A pending or hidden review does NOT enable ratings_available or appear in doctor reviews.
    seed_completed_visit_review(
        env,
        clinic_id=seeded["clinic_a"],
        branch_id=seeded["branch_maadi"],
        doctor_id=seeded["doc_1"],
        service_id=seeded["svc_maadi"],
        stars=5,
        body="Pending unmoderated review.",
        status="pending",
    )
    doc_reviews_pending = web.get(f"/api/v1/directory/doctors/{seeded['doc_1']}/reviews")
    assert doc_reviews_pending.status_code == 200
    assert doc_reviews_pending.json()["ratings_available"] is False
    assert doc_reviews_pending.json()["published_count"] == 0
    assert doc_reviews_pending.json()["items"] == []

    # Publishing a verified completed-visit review enables rating summaries and min_rating filter.
    pub_id = seed_completed_visit_review(
        env,
        clinic_id=seeded["clinic_a"],
        branch_id=seeded["branch_maadi"],
        doctor_id=seeded["doc_1"],
        service_id=seeded["svc_maadi"],
        stars=5,
        body="Verified published feedback.",
        status="published",
    )
    doc_reviews = web.get(f"/api/v1/directory/doctors/{seeded['doc_1']}/reviews")
    assert doc_reviews.status_code == 200
    assert doc_reviews.json()["ratings_available"] is True
    assert doc_reviews.json()["published_count"] == 1
    assert doc_reviews.json()["average_stars"] == 5.0
    assert len(doc_reviews.json()["items"]) == 1
    assert "patient_id" not in doc_reviews.text
    assert "appointment_id" not in doc_reviews.text

    filtered = web.get("/api/v1/directory/local-doctors", params={"min_rating": "4.5"})
    assert filtered.status_code == 200
    assert filtered.json()["ratings_available"] is True
    assert {item["doctor_id"] for item in filtered.json()["items"]} == {seeded["doc_1"]}

    # Withdrawing the only eligible review immediately hides rating summaries and refuses min_rating again.
    with env.db.writer.begin() as db:
        db.execute(text("UPDATE reviews SET status = 'withdrawn' WHERE id = :id"), {"id": pub_id})

    after_withdraw = web.get("/api/v1/directory/local-doctors")
    assert after_withdraw.status_code == 200
    assert after_withdraw.json()["ratings_available"] is False
    assert all(item["rating"] is None for item in after_withdraw.json()["items"])
    assert web.get("/api/v1/directory/local-doctors", params={"min_rating": "4"}).status_code == 422

    # Missing or unpublished doctor returns indistinguishable 404 on reviews endpoint.
    missing = web.get(f"/api/v1/directory/doctors/{uuid4()}/reviews")
    assert missing.status_code == 404
    hide = env.call("POST", f"/admin/clinics/{seeded['clinic_b']}/status", "super_admin", data={
        "action": "disable_publish", "reason_code": "review",
    })
    assert hide.status_code == 200
    unpublished = web.get(f"/api/v1/directory/doctors/{seeded['doc_2']}/reviews")
    assert unpublished.status_code == 404
    assert unpublished.json()["error"] == missing.json()["error"]


def test_negative_authority_matrix_for_branch_insurance_and_coordinates(local_discovery_env):
    env, web = local_discovery_env
    seeded = seed_two_branch_network(env)
    cairo_today = datetime.now(ZoneInfo("Africa/Cairo")).date()

    ins_url = f"/clinics/{seeded['clinic_a']}/branches/{seeded['branch_maadi']}/insurance"
    coord_url = f"/clinics/{seeded['clinic_a']}/branches/{seeded['branch_maadi']}/coordinates"
    ins_payload = {
        "provider_code": "axa-eg",
        "valid_from": cairo_today.isoformat(),
        "terms": "Unauthorized attempt",
    }
    coord_payload = {"lat": "29.962000", "lon": "31.258000"}
    ver = seeded["branch_versions"][seeded["branch_maadi"]]

    # 401 unauthenticated
    assert web.post(f"/api/v1{ins_url}", json=ins_payload).status_code == 401
    assert web.post(f"/api/v1{coord_url}", json=coord_payload, headers={"If-Match": f'"{ver}"'}).status_code == 401

    # 403 patient actor
    assert env.call("POST", ins_url, "patient_1", data=ins_payload).status_code == 403
    assert env.call("POST", coord_url, "patient_1", data=coord_payload, headers={"If-Match": f'"{ver}"'}).status_code == 403

    # 403 Clinic A doctor (member without directory.manage)
    assert env.call("POST", ins_url, "doctor_1", data=ins_payload).status_code == 403
    assert env.call("POST", coord_url, "doctor_1", data=coord_payload, headers={"If-Match": f'"{ver}"'}).status_code == 403

    # 404 foreign Clinic B owner targeting Clinic A
    assert env.call("POST", ins_url, "owner_b", data=ins_payload).status_code == 404
    assert env.call("POST", coord_url, "owner_b", data=coord_payload, headers={"If-Match": f'"{ver}"'}).status_code == 404

    # 404 missing branch
    missing_branch = f"/clinics/{seeded['clinic_a']}/branches/{uuid4()}/insurance"
    assert env.call("POST", missing_branch, "founder", data=ins_payload).status_code == 404

    # 412 stale revision on coordinates
    assert env.call("POST", coord_url, "founder", data=coord_payload, headers={"If-Match": '"1"'}).status_code == 412

    # 200 authorized branch manager (with directory.manage) updates coordinates cleanly
    env.seed_clinic_role("manager_a", seeded["clinic_a"], "clinic_manager", seeded["branch_maadi"])
    ok_coord = env.call("POST", coord_url, "manager_a", data=coord_payload, headers={"If-Match": f'"{ver}"'})
    assert ok_coord.status_code == 200, ok_coord.text
    assert ok_coord.json()["version"] == ver + 1
    assert ok_coord.json()["approved_revision"] == ver + 1
