"""Run the locally authorized relevance cases over the real restricted CAT API."""

import json
from time import perf_counter
from uuid import uuid4

from sqlalchemy import text

from clinic_platform.catalog.projection import approved_aliases
from clinic_platform.identity.crypto import token_digest
from tests.discover_providers.test_publication import _offer
from tests.discover_providers.test_search import FIXTURE
from tests.verify_clinic_directory.conftest import Actor
from tests.verify_clinic_directory.test_offerings_preview import _setup_approved_clinic, _setup_verified_doctor


_AREAS = {"nasr-city": "cairo-nasr", "maadi": "cairo-maadi", "dokki": "giza-dokki", "smouha": "alex-smouha"}


def _identity(db, name, audience):
    email, token, csrf = f"{name}@example.invalid", uuid4().hex, uuid4().hex
    uid = db.scalar(text("""
        INSERT INTO users (status, display_name, email, audience, verified_at)
        VALUES ('active', :name, :email, :audience, statement_timestamp()) RETURNING id
    """), {"name": name, "email": email, "audience": audience})
    db.execute(text("""
        INSERT INTO sessions (user_id, token_digest, auth_version, last_seen_at, expires_at, audience, mfa_at, csrf_digest)
        VALUES (:uid, :token, 1, statement_timestamp(), statement_timestamp() + interval '1 hour',
            :audience, statement_timestamp(), :csrf)
    """), {"uid": uid, "token": token_digest(token), "audience": audience, "csrf": token_digest(csrf)})
    return Actor(uid, email, audience, token, csrf)


def test_fifty_bilingual_searches_over_ten_synthetic_clinics(catalog_env, tmp_path, record_property):
    env, web = catalog_env
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    identifiers = {}
    aliases = {}
    for index, item in enumerate(fixture["listings"], 1):
        owner = f"catalog-owner-{index}"
        doctor = f"catalog-doctor-{index}"
        specialty = item["specialty"].replace("-", "_")
        with env.db.writer.begin() as db:
            env.actors[owner] = _identity(db, owner, "patient")
            env.actors[doctor] = _identity(db, doctor, "staff")
            db.execute(text("""
                INSERT INTO specializations (code, name_ar, name_en) VALUES (:code, :ar, :en)
                ON CONFLICT (code) DO NOTHING
            """), {"code": specialty, "ar": item["specialty_ar"], "en": specialty.replace("_", " ").title()})
        clinic_id, branch_id = _setup_approved_clinic(
            env, owner, item["clinic"], item["clinic_names"]["ar"], item["clinic_names"]["en"],
            f"catalog-branch-{index}", area_code=_AREAS[item["area"]],
        )
        doctor_id = _setup_verified_doctor(env, doctor, item["names"]["ar"], item["names"]["en"], f"CAT-EMS-{index}", specialty)
        # The missing-price case is exercised separately. A published 006 baseline requires an effective fee.
        baseline_fee = item["amount_minor"] if item["amount_minor"] is not None else 41000
        service_code = "new_visit" if item["visit_type"] == "first-visit" else "follow_up"
        _offer(env, clinic_id, branch_id, doctor, owner, doctor_id, baseline_fee, service_code)
        identifiers[item["doctor"], item["clinic"]] = doctor_id, clinic_id
        aliases[doctor_id] = list(item["aliases"].values())

    alias_path = tmp_path / "approved_aliases.json"
    alias_path.write_text(json.dumps(aliases, ensure_ascii=False), encoding="utf-8")
    env.app.state.provider_catalog.approved_aliases = approved_aliases(str(alias_path))
    elapsed = []
    for example in fixture["relevance_labels"]:
        filters = {**example["filters"]}
        if "specialty" in filters:
            filters["specialty"] = filters["specialty"].replace("-", "_")
        start = perf_counter()
        response = web.get("/api/v1/directory/doctors", params={"q": example["q"], **filters},
                           headers={"Accept-Language": example["locale"]})
        elapsed.append(perf_counter() - start)
        assert response.status_code == 200, response.text
        expected = identifiers[example["expected_doctor"], example["expected_clinic"]]
        assert any((row["doctor_id"], row["clinic_id"]) == expected for row in response.json()["items"][:5]), example["case"]
    p95_ms = sorted(elapsed)[47] * 1000
    record_property("catalog_local_50_queries_p95_ms", round(p95_ms, 2))
    print(f"CAT local relevance: {len(elapsed)}/50 top-five, p95 {p95_ms:.2f} ms against ten synthetic clinics")
    assert len(elapsed) == 50 and p95_ms <= 500
