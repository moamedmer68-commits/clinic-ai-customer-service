"""Zero-PII generators for robots.txt, sitemap.xml, llms.txt, and crawler-ready HTML + JSON-LD."""

from __future__ import annotations

from collections.abc import Mapping
import html
import json
import os
import re
from typing import Any
from urllib.parse import quote, urlparse
from xml.sax.saxutils import escape as xml_escape

DEFAULT_PUBLIC_BASE_URL = "https://caredesk.example"

DISALLOWED_PATHS: tuple[str, ...] = (
    "/me",
    "/me/",
    "/work",
    "/work/",
    "/admin",
    "/admin/",
    "/api",
    "/api/",
    "/auth",
    "/auth/",
    "/visits",
    "/visits/",
    "/book",
    "/book/",
    "/payments",
    "/payments/",
    "/webhooks",
    "/webhooks/",
    "/patient",
    "/patient/",
    "/staff",
    "/staff/",
    "/execute",
    "/health",
)

STATIC_PUBLIC_PATHS: tuple[str, ...] = (
    "/",
    "/search",
    "/clinics",
    "/specialties",
    "/nearby",
)

AI_SEARCH_BOTS: tuple[str, ...] = (
    "Googlebot",
    "Bingbot",
    "OAI-SearchBot",
    "PerplexityBot",
    "ClaudeBot",
)

_PRIVATE_PREFIXES: tuple[str, ...] = (
    "/me",
    "/work",
    "/admin",
    "/api",
    "/auth",
    "/visits",
    "/book",
    "/payments",
    "/webhooks",
    "/patient",
    "/staff",
    "/execute",
    "/health",
)

_SLUG_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_UUID_PATTERN = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE)

_FAQ_ENTRIES: tuple[dict[str, dict[str, str]], ...] = (
    {
        "q": {
            "ar": "كيف أحجز موعد عيادة موثق عبر CareDesk؟",
            "en": "How do I book a verified clinic appointment on CareDesk?",
        },
        "a": {
            "ar": "ابحث بالتخصص أو المنطقة أو اسم الطبيب المعتمد، اختر الفرع والوقت المتاح، وراجع السعر وسياسة الإلغاء قبل تأكيد الحجز.",
            "en": "Search by specialty, area, or verified doctor name, choose an available branch and time, and review the fee and cancellation policy before confirming.",
        },
    },
    {
        "q": {
            "ar": "هل العيادات والأطباء المعروضون في الدليل العام معتمدون؟",
            "en": "Are clinics and doctors listed in the public directory verified?",
        },
        "a": {
            "ar": "نعم، لا تظهر في الدليل العام إلا العيادات والأطباء المعتمدون والمنشورون رسميًا، وتُخفى تلقائيًا أي جهة موقوفة أو غير معتمدة.",
            "en": "Yes. Only officially verified and published clinics and doctors appear in the public directory; unverified or suspended entities are automatically excluded.",
        },
    },
    {
        "q": {
            "ar": "هل محركات البحث أو الذكاء الاصطناعي تصل إلى بيانات المرضى أو الحجوزات الخاصة؟",
            "en": "Can search engines or AI crawlers access private patient records or bookings?",
        },
        "a": {
            "ar": "لا، جميع مسارات المرضى والموظفين والإدارة محجوبة عن الزحف والفهرسة (`noindex, nofollow` و`Disallow`) ولا تُعرض إلا المعلومات العامة المعتمدة للعيادات والأطباء.",
            "en": "No. All patient, staff, and administration routes are blocked from crawling and indexing (`noindex, nofollow` and `Disallow`); only verified public clinic and doctor profiles are exposed.",
        },
    },
)


def public_base_url(configured: str | None = None) -> str:
    raw = (configured if configured is not None else os.getenv("CAREDESK_PUBLIC_BASE_URL", "")).strip()
    if not raw:
        return DEFAULT_PUBLIC_BASE_URL
    parsed = urlparse(raw)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.params or parsed.query or parsed.fragment:
        return DEFAULT_PUBLIC_BASE_URL
    path = parsed.path.rstrip("/")
    return f"{parsed.scheme}://{parsed.netloc}{path}"


def is_private_path(path: str) -> bool:
    clean = "/" + path.strip().lstrip("/")
    lowered = clean.lower()
    for prefix in _PRIVATE_PREFIXES:
        if lowered == prefix or lowered.startswith(prefix + "/"):
            return True
    return False


def _pick_label(labels: Mapping[str, Any] | None, locale: str, fallback: str = "") -> str:
    if not isinstance(labels, Mapping):
        return fallback
    primary = "ar" if locale.startswith("ar") else "en"
    secondary = "en" if primary == "ar" else "ar"
    for key in (primary, secondary):
        val = labels.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return fallback


def _safe_json_ld(payload: Any) -> str:
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return encoded.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def extract_public_entities(snapshot: Mapping[str, Any] | None) -> dict[str, Any]:
    """Normalize verified public clinics, doctors, and specialties from DirectoryProjection output."""
    if not isinstance(snapshot, Mapping):
        return {"clinics": [], "doctors": [], "specialties": []}

    clinics: list[dict[str, Any]] = []
    seen_clinics: set[str] = set()
    for clinic in snapshot.get("clinics") or ():
        if not isinstance(clinic, Mapping):
            continue
        slug = str(clinic.get("slug") or "").strip()
        clinic_id = str(clinic.get("id") or "").strip()
        identifier = slug if _SLUG_PATTERN.fullmatch(slug) else clinic_id
        if not identifier or identifier in seen_clinics:
            continue
        seen_clinics.add(identifier)
        clinics.append({
            "id": clinic_id,
            "slug": slug or clinic_id,
            "identifier": identifier,
            "name": clinic.get("name") or {},
            "branches": list(clinic.get("branches") or ()),
        })

    doctors_by_id: dict[str, dict[str, Any]] = {}
    specialties_by_code: dict[str, dict[str, str]] = {}
    for card in snapshot.get("cards") or ():
        if not isinstance(card, Mapping):
            continue
        doctor_id = str(card.get("doctor_id") or "").strip()
        if not _UUID_PATTERN.fullmatch(doctor_id):
            continue
        doc = doctors_by_id.setdefault(
            doctor_id,
            {
                "id": doctor_id,
                "name": card.get("doctor") or {},
                "specialties": {},
                "clinics": {},
            },
        )
        for spec in card.get("specialties") or ():
            if isinstance(spec, Mapping) and spec.get("code"):
                code = str(spec["code"]).strip()
                if code:
                    entry = {"code": code, "ar": str(spec.get("ar") or ""), "en": str(spec.get("en") or "")}
                    doc["specialties"][code] = entry
                    specialties_by_code.setdefault(code, entry)
        cid = str(card.get("clinic_id") or "").strip()
        if cid:
            doc["clinics"][cid] = {
                "clinic_id": cid,
                "clinic": card.get("clinic") or {},
                "branch": card.get("branch") or {},
                "area": card.get("area") or {},
            }

    doctors = [
        {
            "id": doc["id"],
            "name": doc["name"],
            "specialties": list(doc["specialties"].values()),
            "clinics": list(doc["clinics"].values()),
        }
        for doc in sorted(doctors_by_id.values(), key=lambda item: item["id"])
    ]
    specialties = sorted(specialties_by_code.values(), key=lambda item: item["code"])
    clinics.sort(key=lambda item: item["identifier"])
    return {"clinics": clinics, "doctors": doctors, "specialties": specialties}


def render_robots_txt(base_url: str) -> str:
    lines: list[str] = [
        "# CareDesk Public Discovery Crawl Policy",
        "# Allows search & AI discovery crawlers on verified public pages only.",
        "# Blocks all private patient, staff, admin, auth, booking, and payment routes.",
        "",
    ]
    for bot in ("*", *AI_SEARCH_BOTS):
        lines.append(f"User-agent: {bot}")
        lines.append("Allow: /")
        lines.append("Allow: /search")
        lines.append("Allow: /clinics")
        lines.append("Allow: /specialties")
        lines.append("Allow: /doctors/")
        lines.append("Allow: /nearby")
        lines.append("Allow: /llms.txt")
        for blocked in DISALLOWED_PATHS:
            lines.append(f"Disallow: {blocked}")
        lines.append("")
    lines.append(f"Sitemap: {base_url}/sitemap.xml")
    return "\n".join(lines) + "\n"


def _sitemap_url_block(base_url: str, path: str) -> str:
    clean_path = "/" if path == "/" else "/" + path.lstrip("/")
    canonical = f"{base_url}{clean_path}"
    ar_href = f"{canonical}?lang=ar-EG"
    en_href = f"{canonical}?lang=en"
    return (
        "  <url>\n"
        f"    <loc>{xml_escape(canonical)}</loc>\n"
        f'    <xhtml:link rel="alternate" hreflang="ar-EG" href="{xml_escape(ar_href)}" />\n'
        f'    <xhtml:link rel="alternate" hreflang="en" href="{xml_escape(en_href)}" />\n'
        f'    <xhtml:link rel="alternate" hreflang="x-default" href="{xml_escape(canonical)}" />\n'
        "  </url>"
    )


def render_sitemap_xml(base_url: str, snapshot: Mapping[str, Any] | None = None) -> str:
    entities = extract_public_entities(snapshot)
    paths: list[str] = list(STATIC_PUBLIC_PATHS)
    for clinic in entities["clinics"]:
        paths.append(f"/clinics/{quote(clinic['identifier'], safe='')}")
    for doctor in entities["doctors"]:
        paths.append(f"/doctors/{quote(doctor['id'], safe='')}")

    blocks = "\n".join(_sitemap_url_block(base_url, path) for path in paths)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
        '        xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        f"{blocks}\n"
        "</urlset>\n"
    )


def render_llms_txt(base_url: str, snapshot: Mapping[str, Any] | None = None) -> str:
    entities = extract_public_entities(snapshot)
    lines: list[str] = [
        "# CareDesk",
        "",
        "> Bilingual (Arabic ar-EG & English) verified clinic directory, live appointment scheduling, and patient visit platform in Egypt.",
        "> منصة CareDesk ثنائية اللغة (العربية المصرية والإنجليزية) لاكتشاف العيادات والأطباء المعتمدين وحجز المواعيد في مصر.",
        "",
        "## Public Discovery Pages",
        f"- [CareDesk Home & Verified Directory]({base_url}/): Search verified clinics and doctors in Arabic (ar-EG) and English.",
        f"- [Doctor & Specialty Search]({base_url}/search): Filter verified doctors by specialty, governorate, area, and consultation fees.",
        f"- [Verified Clinics Directory]({base_url}/clinics): Browse officially verified clinics, branches, and public operating hours.",
        f"- [Medical Specialties]({base_url}/specialties): Browse published clinical specialties.",
        f"- [Nearby Clinics Discovery]({base_url}/nearby): Consent-gated nearby search with manual governorate/area fallback and zero location retention.",
        f"- [XML Sitemap]({base_url}/sitemap.xml): Machine-readable index of verified public pages.",
        "",
        "## Verification, Trust & Privacy Guarantees",
        "- Only independently verified and published clinics and doctors appear in public listings.",
        "- Consultation fees and cancellation policies are shown explicitly before booking confirmation.",
        "- Private patient accounts, bookings, clinic staff shifts, and platform administration are excluded from search and AI indexing.",
        "",
    ]

    if entities["specialties"]:
        lines.append("## Published Specialties")
        for spec in entities["specialties"][:30]:
            ar = spec.get("ar") or spec["code"]
            en = spec.get("en") or spec["code"]
            lines.append(f"- {en} ({ar}) — `{spec['code']}`")
        lines.append("")

    if entities["clinics"]:
        lines.append("## Verified Public Clinics")
        for clinic in entities["clinics"][:50]:
            en = _pick_label(clinic["name"], "en", clinic["identifier"])
            ar = _pick_label(clinic["name"], "ar", en)
            href = f"{base_url}/clinics/{quote(clinic['identifier'], safe='')}"
            lines.append(f"- [{en} / {ar}]({href})")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _build_org_json_ld(base_url: str, locale: str) -> list[dict[str, Any]]:
    is_ar = locale.startswith("ar")
    org = {
        "@context": "https://schema.org",
        "@type": "MedicalOrganization",
        "name": "CareDesk",
        "url": base_url,
        "description": (
            "منصة CareDesk لاكتشاف العيادات والأطباء المعتمدين وحجز المواعيد في مصر."
            if is_ar
            else "CareDesk verified clinic discovery and appointment scheduling platform in Egypt."
        ),
        "areaServed": {"@type": "Country", "name": "Egypt"},
        "availableLanguage": ["ar-EG", "en"],
    }
    faq = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": entry["q"]["ar" if is_ar else "en"],
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": entry["a"]["ar" if is_ar else "en"],
                },
            }
            for entry in _FAQ_ENTRIES
        ],
    }
    return [org, faq]


def _build_breadcrumbs(base_url: str, items: list[tuple[str, str]]) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": idx,
                "name": name,
                "item": f"{base_url}{path}",
            }
            for idx, (name, path) in enumerate(items, start=1)
        ],
    }


def _html_shell(
    *,
    base_url: str,
    path: str,
    locale: str,
    title: str,
    description: str,
    heading: str,
    body_html: str,
    robots: str,
    json_ld: list[dict[str, Any]] | None = None,
) -> str:
    is_ar = locale.startswith("ar")
    lang = "ar-EG" if is_ar else "en"
    direction = "rtl" if is_ar else "ltr"
    clean_path = "/" if path == "/" else "/" + path.lstrip("/")
    canonical = f"{base_url}{clean_path}"
    alt_links = ""
    og_tags = ""
    if robots.startswith("index"):
        alt_links = (
            f'  <link rel="canonical" href="{html.escape(canonical, quote=True)}" />\n'
            f'  <link rel="alternate" hreflang="ar-EG" href="{html.escape(canonical + "?lang=ar-EG", quote=True)}" />\n'
            f'  <link rel="alternate" hreflang="en" href="{html.escape(canonical + "?lang=en", quote=True)}" />\n'
            f'  <link rel="alternate" hreflang="x-default" href="{html.escape(canonical, quote=True)}" />\n'
        )
        og_tags = (
            f'  <meta property="og:type" content="website" />\n'
            f'  <meta property="og:site_name" content="CareDesk" />\n'
            f'  <meta property="og:title" content="{html.escape(title, quote=True)}" />\n'
            f'  <meta property="og:description" content="{html.escape(description, quote=True)}" />\n'
            f'  <meta property="og:url" content="{html.escape(canonical, quote=True)}" />\n'
            f'  <meta property="og:locale" content="{"ar_EG" if is_ar else "en_US"}" />\n'
        )
    ld_scripts = ""
    for item in json_ld or ():
        ld_scripts += f'  <script type="application/ld+json">{_safe_json_ld(item)}</script>\n'

    return (
        "<!DOCTYPE html>\n"
        f'<html lang="{lang}" dir="{direction}">\n'
        "<head>\n"
        '  <meta charset="UTF-8" />\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1.0" />\n'
        f'  <title>{html.escape(title)}</title>\n'
        f'  <meta name="description" content="{html.escape(description, quote=True)}" />\n'
        f'  <meta name="robots" content="{html.escape(robots, quote=True)}" />\n'
        '  <meta name="referrer" content="strict-origin-when-cross-origin" />\n'
        f"{alt_links}"
        f"{og_tags}"
        f"{ld_scripts}"
        "</head>\n"
        "<body>\n"
        "  <header>\n"
        '    <nav aria-label="CareDesk public navigation">\n'
        f'      <a href="{html.escape(base_url + "/", quote=True)}">CareDesk</a>\n'
        f'      <a href="{html.escape(base_url + "/search", quote=True)}">{"ابحث عن طبيب" if is_ar else "Search Doctors"}</a>\n'
        f'      <a href="{html.escape(base_url + "/clinics", quote=True)}">{"العيادات المعتمدة" if is_ar else "Verified Clinics"}</a>\n'
        f'      <a href="{html.escape(base_url + "/specialties", quote=True)}">{"التخصصات" if is_ar else "Specialties"}</a>\n'
        "    </nav>\n"
        "  </header>\n"
        "  <main>\n"
        f"    <h1>{html.escape(heading)}</h1>\n"
        f"    {body_html}\n"
        "  </main>\n"
        "</body>\n"
        "</html>\n"
    )


def render_crawler_html(
    base_url: str,
    raw_path: str,
    locale: str = "ar-EG",
    snapshot: Mapping[str, Any] | None = None,
) -> tuple[int, str]:
    """Render crawler-friendly semantic HTML + JSON-LD for verified public routes only."""
    norm_locale = "ar-EG" if str(locale or "").strip().lower().startswith("ar") else "en"
    is_ar = norm_locale == "ar-EG"
    parsed_path = urlparse(raw_path or "/").path or "/"
    clean_path = "/" if parsed_path == "/" else "/" + parsed_path.strip("/")

    if is_private_path(clean_path):
        body = _html_shell(
            base_url=base_url,
            path="/",
            locale=norm_locale,
            title="CareDesk",
            description="Page unavailable.",
            heading="Page unavailable",
            body_html="<p>This route is not publicly indexable.</p>",
            robots="noindex, nofollow",
        )
        return 404, body

    entities = extract_public_entities(snapshot)

    if clean_path in STATIC_PUBLIC_PATHS:
        titles = {
            "/": ("CareDesk | احجز عيادات وأطباء معتمدين في مصر", "CareDesk | Verified Clinic & Doctor Booking in Egypt"),
            "/search": ("CareDesk | البحث عن طبيب معتمد", "CareDesk | Search Verified Doctors"),
            "/clinics": ("CareDesk | دليل العيادات المعتمدة", "CareDesk | Verified Clinics Directory"),
            "/specialties": ("CareDesk | التخصصات الطبية", "CareDesk | Medical Specialties"),
            "/nearby": ("CareDesk | عيادات قريبة منك", "CareDesk | Nearby Verified Clinics"),
        }
        title = titles[clean_path][0 if is_ar else 1]
        description = (
            "اكتشف العيادات والأطباء المعتمدين في مصر، قارن الأسعار والتخصصات، واحجز موعدك مباشرة عبر CareDesk."
            if is_ar
            else "Discover verified clinics and doctors in Egypt, compare transparent fees and specialties, and book directly on CareDesk."
        )
        faq_items = "".join(
            f"<details><summary>{html.escape(item['q']['ar' if is_ar else 'en'])}</summary>"
            f"<p>{html.escape(item['a']['ar' if is_ar else 'en'])}</p></details>"
            for item in _FAQ_ENTRIES
        )
        clinic_links = "".join(
            f'<li><a href="{html.escape(base_url + "/clinics/" + quote(c["identifier"], safe=""), quote=True)}">'
            f'{html.escape(_pick_label(c["name"], norm_locale, c["identifier"]))}</a></li>'
            for c in entities["clinics"][:25]
        )
        body_html = (
            f"<p>{html.escape(description)}</p>"
            + (f'<section aria-label="Verified clinics"><ul>{clinic_links}</ul></section>' if clinic_links else "")
            + f'<section aria-label="Frequently asked questions">{faq_items}</section>'
        )
        return 200, _html_shell(
            base_url=base_url,
            path=clean_path,
            locale=norm_locale,
            title=title,
            description=description,
            heading=title,
            body_html=body_html,
            robots="index, follow",
            json_ld=_build_org_json_ld(base_url, norm_locale),
        )

    parts = clean_path.strip("/").split("/")
    if len(parts) == 2 and parts[0] == "clinics":
        target = parts[1]
        clinic = next((c for c in entities["clinics"] if c["slug"] == target or c["id"] == target), None)
        if clinic is not None:
            clinic_name = _pick_label(clinic["name"], norm_locale, clinic["identifier"])
            branches = clinic["branches"]
            area_labels = [
                _pick_label(b.get("area"), norm_locale)
                for b in branches
                if isinstance(b, Mapping) and b.get("area")
            ]
            area_summary = ("، " if is_ar else ", ").join(a for a in area_labels if a)
            description = (
                f"{clinic_name} — عيادة معتمدة على CareDesk" + (f" ({area_summary})" if area_summary else "")
                if is_ar
                else f"{clinic_name} — verified clinic on CareDesk" + (f" ({area_summary})" if area_summary else "")
            )
            clinic_path = f"/clinics/{quote(clinic['identifier'], safe='')}"
            schema_clinic: dict[str, Any] = {
                "@context": "https://schema.org",
                "@type": "MedicalClinic",
                "name": clinic_name,
                "url": f"{base_url}{clinic_path}",
            }
            if branches and isinstance(branches[0], Mapping):
                first_branch = branches[0]
                if first_branch.get("phone"):
                    schema_clinic["telephone"] = str(first_branch["phone"])
                addr = first_branch.get("address") or {}
                street = addr.get("street_ar" if is_ar else "street_en") or addr.get("street_en") or addr.get("street_ar")
                locality = _pick_label(first_branch.get("area"), norm_locale)
                if street or locality:
                    schema_clinic["address"] = {
                        "@type": "PostalAddress",
                        **({"streetAddress": str(street)} if street else {}),
                        **({"addressLocality": locality} if locality else {}),
                        "addressCountry": "EG",
                    }
            breadcrumbs = _build_breadcrumbs(
                base_url,
                [
                    ("CareDesk", "/"),
                    ("العيادات المعتمدة" if is_ar else "Verified Clinics", "/clinics"),
                    (clinic_name, clinic_path),
                ],
            )
            branch_list = "".join(
                f"<li>{html.escape(_pick_label(b.get('name'), norm_locale))}</li>"
                for b in branches
                if isinstance(b, Mapping)
            )
            return 200, _html_shell(
                base_url=base_url,
                path=clinic_path,
                locale=norm_locale,
                title=f"{clinic_name} | CareDesk",
                description=description,
                heading=clinic_name,
                body_html=f"<p>{html.escape(description)}</p>" + (f"<ul>{branch_list}</ul>" if branch_list else ""),
                robots="index, follow",
                json_ld=[schema_clinic, breadcrumbs],
            )

    if len(parts) == 2 and parts[0] == "doctors":
        target = parts[1]
        doctor = next((d for d in entities["doctors"] if d["id"] == target), None)
        if doctor is not None:
            doc_name = _pick_label(doctor["name"], norm_locale, doctor["id"])
            spec_names = [
                _pick_label(spec, norm_locale, spec.get("code", ""))
                for spec in doctor["specialties"]
            ]
            spec_text = ("، " if is_ar else ", ").join(s for s in spec_names if s)
            description = (
                f"{doc_name}" + (f" — {spec_text}" if spec_text else "") + " | طبيب معتمد على CareDesk"
                if is_ar
                else f"{doc_name}" + (f" — {spec_text}" if spec_text else "") + " | Verified doctor on CareDesk"
            )
            doc_path = f"/doctors/{quote(doctor['id'], safe='')}"
            schema_doc: dict[str, Any] = {
                "@context": "https://schema.org",
                "@type": "Physician",
                "name": doc_name,
                "url": f"{base_url}{doc_path}",
            }
            if spec_names:
                schema_doc["medicalSpecialty"] = spec_names
            breadcrumbs = _build_breadcrumbs(
                base_url,
                [
                    ("CareDesk", "/"),
                    ("الأطباء المعتمدون" if is_ar else "Verified Doctors", "/search"),
                    (doc_name, doc_path),
                ],
            )
            return 200, _html_shell(
                base_url=base_url,
                path=doc_path,
                locale=norm_locale,
                title=f"{doc_name} | CareDesk",
                description=description,
                heading=doc_name,
                body_html=f"<p>{html.escape(description)}</p>",
                robots="index, follow",
                json_ld=[schema_doc, breadcrumbs],
            )

    not_found_body = _html_shell(
        base_url=base_url,
        path="/",
        locale=norm_locale,
        title="CareDesk",
        description="Not found.",
        heading="Not found",
        body_html="<p>The requested public profile is not available.</p>",
        robots="noindex, nofollow",
    )
    return 404, not_found_body
