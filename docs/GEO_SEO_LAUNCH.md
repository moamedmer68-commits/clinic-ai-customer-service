# CareDesk Technical GEO & SEO Launch Runbook

This runbook documents the **pre-launch technical GEO (Generative Engine Optimization) & SEO layer** built into CareDesk and the **post-deployment steps** required once a real production domain is live.

## 1. What Is Already Implemented in Code (Pre-Launch)

- **Crawler & AI Discovery Endpoints (`clinic_platform/geo_seo/`):**
  - `GET /robots.txt`: Explicitly permits `Googlebot`, `Bingbot`, `OAI-SearchBot`, `PerplexityBot`, and `ClaudeBot` on public discovery paths (`/`, `/search`, `/clinics`, `/specialties`, `/doctors/`, `/nearby`, `/llms.txt`) while blocking all private routes (`/me`, `/work`, `/admin`, `/api`, `/auth`, `/visits`, `/book`, `/payments`, `/webhooks`, `/patient`, `/staff`, `/execute`, `/health`).
  - `GET /sitemap.xml`: Valid XML Sitemap 0.9 with bilingual `xhtml:link` alternates (`ar-EG`, `en`, `x-default`) covering static public routes plus **only verified, published, non-suspended** clinic (`/clinics/{slug}`) and doctor (`/doctors/{id}`) profiles from `catalog_current_previews()`.
  - `GET /llms.txt`: Structured bilingual (Arabic + English) summary for AI engines listing verified public discovery endpoints, published specialties, and verified clinics with zero PII or internal routes.
  - `GET /geo/render?path=<path>&lang=<ar-EG|en>`: Lightweight semantic HTML5 + `application/ld+json` (`MedicalOrganization`, `FAQPage`, `MedicalClinic`, `Physician`, `BreadcrumbList`) snapshot for search and AI crawlers without needing JS execution. Returns `404` + `X-Robots-Tag: noindex, nofollow` for any private path or unverified entity.
- **Frontend Metadata & Structured Data (`frontend/src/seo/metadata.ts`):**
  - Emits bilingual `<title>`, `<meta name="description">`, `canonical`, `hreflang` (`ar-EG`, `en`, `x-default`), OpenGraph tags, and `JSON-LD` on public discovery and verified profile pages.
  - Forces `<meta name="robots" content="noindex, nofollow">` and strips public `canonical`/`JSON-LD` on all `/me/*`, `/work/*`, `/admin/*`, `/visits/*`, `/book/*`, and `/payments/*` routes.
- **Configuration:** Set `CAREDESK_PUBLIC_BASE_URL=https://<your-production-domain>` in the API environment before launch (falls back safely to `https://caredesk.example`).

## 2. Post-Deployment Launch Checklist (Run After Domain Is Live)

1. **Configure Canonical Origin:** Set `CAREDESK_PUBLIC_BASE_URL=https://<approved-domain>` and verify `GET /robots.txt`, `GET /sitemap.xml`, and `GET /llms.txt` over HTTPS return the live domain.
2. **Submit to Google Search Console:** Verify domain ownership via DNS TXT record and submit `https://<domain>/sitemap.xml`.
3. **Submit to Bing Webmaster Tools (critical for ChatGPT Search):** Verify ownership (or import from Google Search Console) and submit `https://<domain>/sitemap.xml` plus enable IndexNow if approved.
4. **Validate Structured Data:** Run Google Rich Results Test and Schema.org Validator against `/geo/render?path=/&lang=ar-EG`, a verified `/clinics/<slug>` page, and a verified `/doctors/<id>` page.
5. **Verify Privacy Boundaries:** Confirm `curl -I https://<domain>/me/visits`, `/work/today`, and `/admin` never appear in `/sitemap.xml` or `/llms.txt` and carry `noindex, nofollow`.
6. **Build External Authority (GEO Trust Signals):** Claim verified Google Business Profiles per participating clinic branch (consistent NAP: Name, Address, Phone matching CareDesk), publish bilingual healthcare FAQs/guides, and ensure third-party citations link cleanly to canonical clinic/platform URLs.
