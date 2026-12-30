"""PG16 verification for CareDesk Technical GEO & SEO endpoints (robots.txt, sitemap.xml, llms.txt, JSON-LD)."""

from __future__ import annotations

import json
import re
from xml.etree import ElementTree

from fastapi.testclient import TestClient

from clinic_platform.geo_seo.service import public_base_url
from tests.secure_account_lifecycle.conftest import migrate
from tests.verify_clinic_directory.conftest import directory_env, identity_postgres  # noqa: F401
from tests.verify_clinic_directory.test_offerings_preview import _setup_approved_clinic, _setup_verified_doctor


def _extract_json_ld(html_text: str) -> list[dict]:
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html_text, flags=re.DOTALL)
    return [json.loads(block) for block in blocks]


def test_public_base_url_sanitization():
    assert public_base_url("https://caredesk.eg/") == "https://caredesk.eg"
    assert public_base_url("javascript:alert(1)") == "https://caredesk.example"
    assert public_base_url("https://caredesk.eg/?q=bad") == "https://caredesk.example"
    assert public_base_url("") == "https://caredesk.example"


def test_geo_seo_endpoints_expose_verified_public_entities_only_and_block_private_routes(monkeypatch, request):
    monkeypatch.setenv("PROVIDER_DISCOVERY_ENABLED", "true")
    monkeypatch.setenv("CAREDESK_PUBLIC_BASE_URL", "https://caredesk.eg")
    env = request.getfixturevalue("directory_env")
    migrate(env.db, "upgrade", "005_discover_providers")
    assert env.app.state.provider_catalog is not None

    # Create one APPROVED public clinic + verified doctor with an active service/price,
    # and one DRAFT (unverified) clinic that MUST NOT appear in sitemap, llms.txt, or crawler HTML.
    clinic_ok, branch_ok = _setup_approved_clinic(
        env, "founder", "nile-care", "عيادة النيل المعتمدة", "Nile Verified Clinic", "nile"
    )
    doctor_ok = _setup_verified_doctor(env, "doctor_1", "د. عمر سالم", "Dr. Omar Salem", "EMS-5501")
    scope = f"/clinics/{clinic_ok}/branches/{branch_ok}"
    env.seed_clinic_role("doctor_1", clinic_ok, "doctor", branch_ok)
    assign = env.call("POST", scope + "/assignments", "founder", data={"doctor_id": doctor_ok, "active_from": "2026-12-01"})
    assert assign.status_code == 201, assign.text
    svc = env.call(
        "POST",
        scope + "/services",
        "founder",
        data={
            "doctor_branch_id": assign.json()["id"],
            "consultation_type_code": "new_visit",
            "minutes": 20,
            "labels": {"ar": "كشف باطنة", "en": "Internal Medicine"},
            "buffer_after": 5,
        },
    )
    assert svc.status_code == 201, svc.text
    prc = env.call(
        "POST",
        scope + "/prices",
        "founder",
        data={"service_id": svc.json()["service_id"], "amount_minor": 30000, "valid_from": "2026-12-01T00:00:00+00:00"},
    )
    assert prc.status_code == 201, prc.text

    # Unverified draft clinic must remain strictly excluded.
    draft = env.call(
        "POST",
        "/applications",
        "owner_b",
        data={
            "slug": "secret-draft-clinic",
            "legal_name": "Secret Draft LLC",
            "name_ar": "عيادة مسودة خاصة",
            "name_en": "Secret Draft Clinic",
            "branch": {
                "code": "draft-main",
                "name_ar": "فرع مسودة",
                "name_en": "Draft Main",
                "area_code": "cairo-nasr",
                "public_phone": "+20224009999",
                "tz": "Africa/Cairo",
                "address": {"street_en": "Draft St"},
            },
        },
    )
    assert draft.status_code == 201, draft.text

    client = TestClient(env.app)

    # 1. robots.txt allows search & AI discovery bots on public routes and disallows all private surfaces.
    robots = client.get("/robots.txt")
    assert robots.status_code == 200
    assert "text/plain" in robots.headers["content-type"]
    assert robots.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    for bot in ("Googlebot", "Bingbot", "OAI-SearchBot", "PerplexityBot", "ClaudeBot"):
        assert f"User-agent: {bot}" in robots.text
    for blocked in ("Disallow: /me", "Disallow: /work", "Disallow: /admin", "Disallow: /api", "Disallow: /payments", "Disallow: /webhooks"):
        assert blocked in robots.text
    assert "Sitemap: https://caredesk.eg/sitemap.xml" in robots.text

    # 2. sitemap.xml is valid XML with hreflang alternates, verified clinic/doctor, and zero draft/private entries.
    sitemap = client.get("/sitemap.xml")
    assert sitemap.status_code == 200
    assert "application/xml" in sitemap.headers["content-type"]
    root = ElementTree.fromstring(sitemap.text)
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9", "xhtml": "http://www.w3.org/1999/xhtml"}
    locs = [el.text for el in root.findall("sm:url/sm:loc", ns)]
    assert "https://caredesk.eg/" in locs
    assert "https://caredesk.eg/search" in locs
    assert "https://caredesk.eg/clinics/nile-care" in locs
    assert f"https://caredesk.eg/doctors/{doctor_ok}" in locs
    assert all("secret-draft-clinic" not in loc for loc in locs)
    assert all(not any(priv in loc for priv in ("/me", "/work", "/admin", "/visits", "/api")) for loc in locs)
    alternates = root.findall("sm:url/xhtml:link", ns)
    assert any(link.attrib.get("hreflang") == "ar-EG" for link in alternates)
    assert any(link.attrib.get("hreflang") == "en" for link in alternates)

    # 3. llms.txt exposes bilingual public summary and verified clinic only (zero draft/private/PII).
    llms = client.get("/llms.txt")
    assert llms.status_code == 200
    assert "# CareDesk" in llms.text
    assert "Nile Verified Clinic" in llms.text
    assert "عيادة النيل المعتمدة" in llms.text
    assert "secret-draft-clinic" not in llms.text
    assert "/admin" not in llms.text and "/work" not in llms.text

    # 4. Crawler-ready semantic HTML + JSON-LD for landing, clinic, and doctor; 404 + noindex on private/unverified.
    home_ar = client.get("/geo/render", params={"path": "/", "lang": "ar-EG"})
    assert home_ar.status_code == 200
    assert 'lang="ar-EG" dir="rtl"' in home_ar.text
    assert '<meta name="robots" content="index, follow"' in home_ar.text
    assert 'rel="canonical" href="https://caredesk.eg/"' in home_ar.text
    home_ld = _extract_json_ld(home_ar.text)
    assert {node["@type"] for node in home_ld} == {"MedicalOrganization", "FAQPage"}

    clinic_html = client.get("/geo/render", params={"path": "/clinics/nile-care", "lang": "en"})
    assert clinic_html.status_code == 200
    clinic_ld = _extract_json_ld(clinic_html.text)
    assert {node["@type"] for node in clinic_ld} == {"MedicalClinic", "BreadcrumbList"}
    assert any(node.get("name") == "Nile Verified Clinic" for node in clinic_ld)

    doctor_html = client.get("/geo/render", params={"path": f"/doctors/{doctor_ok}", "lang": "ar-EG"})
    assert doctor_html.status_code == 200
    doctor_ld = _extract_json_ld(doctor_html.text)
    assert {node["@type"] for node in doctor_ld} == {"Physician", "BreadcrumbList"}
    assert any(node.get("name") == "د. عمر سالم" for node in doctor_ld)

    for forbidden in ("/me/visits", "/work/today", "/admin", "/clinics/secret-draft-clinic", "/doctors/00000000-0000-0000-0000-000000000001"):
        res = client.get("/geo/render", params={"path": forbidden, "lang": "en"})
        assert res.status_code == 404
        assert res.headers.get("x-robots-tag") == "noindex, nofollow"
        assert '<meta name="robots" content="noindex, nofollow"' in res.text
        assert "Secret Draft Clinic" not in res.text
        assert _extract_json_ld(res.text) == []
