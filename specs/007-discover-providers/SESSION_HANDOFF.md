# Feature 007 session handoff

**2026-12-29** · `feature/007-discover-providers` · `.worktrees/007` · base `f60827e` + governance `24efecb`

## Status summary

- **Tasks:** **23 of 25 complete** (`T001`–`T023`).
  - **`T024` (`SC-003` — independent bilingual human walkthroughs & native `ar-EG` review)** remains **OPEN** in [review.md](review.md).
  - **`T025` (live Feature 008 SCH read adapter integration)** remains **OPEN** until Feature 007 and Feature 008 are integrated; date filtering stays fail-closed (`503 availability_unavailable`) on the fixture boundary.
- **Entry & governance:** Provisional local isolated development authorized under [CareDesk Constitution 0.3.0](../../docs/master/OWNER_RATIFICATION_0.3.0.md) and documented in [entry.md](entry.md). Feature 006 merge gate (`T017`/`SC-004`), Risk Register decisions (`D01`, `D03`, `D04`), and production release authorization remain separate open gates.
- **Default-off boundary:** Backend routes mount only when `PROVIDER_DISCOVERY_ENABLED=true`. Frontend lazy `Discovery` bundle mounts only when `VITE_PROVIDER_DISCOVERY_ENABLED=1`.

## Delivered artifacts

- **Database & Backend:**
  - `migrations/versions/005_discover_providers.py` (additive `catalog_current_previews()` security-definer read function granted to restricted runtime role, reversible to `004_verify_clinic_directory`).
  - `clinic_platform/catalog/{__init__.py,projection.py,availability.py,search.py,routes.py}` and default-off wiring in `main.py` (`CatalogAccessFilter` log redaction, filter/locale/revision-bound keyset cursors, strict field allowlist, approved synthetic alias boundary).
  - `specs/007-discover-providers/contracts/provider-discovery.openapi.yml` and `specs/007-discover-providers/schedule-fixtures.json`.
- **Frontend & Reverse Proxy:**
  - `frontend/src/features/search/{Discovery.tsx,Results.tsx,DoctorProfile.tsx,Compare.tsx,ClinicProfile.tsx,Details.tsx,api.ts,messages.ts,navigation.tsx,discovery.css}` lazily loaded behind `VITE_PROVIDER_DISCOVERY_ENABLED=1` in `frontend/src/App.tsx`, with `qrcode` / `jsqr` support and query-free `access_log off` location blocks in `frontend/nginx.conf` and `frontend/vite.config.ts`.
- **Tests & CI:**
  - `tests/discover_providers/{conftest.py,test_default_off.py,test_publication.py,test_search.py,test_relevance_performance.py}`
  - `frontend/playwright.discovery.config.ts` and `frontend/discovery-tests/{fixtures.ts,search.spec.ts,compare.spec.ts,clinic-links.spec.ts}`
  - Updated `.github/workflows/ci.yml` (isolated `007` PostgreSQL 16 matrix suite, `baseline` ignore, `frontend` discovery Playwright run, 6-suite disjoint discovery check) and `docs/CI_CD.md`.

## Verified evidence summary

See [evidence.md](evidence.md) and [design-review.md](design-review.md) for full details:
- **Backend:** **218 passed, 0 failed, 0 skipped** (`tests/discover_providers`: 10/10 with **50/50 top-five relevance, `p95 = 16.49 ms <= 500 ms`**; `tests/verify_clinic_directory`: 6/6; non-PG baseline: 202/202), plus `compileall`, CI/OpenAPI YAML validation, and Alembic single-head checks (`migrations -> 005_discover_providers`, `rehearsal -> 004_privacy_restore`).
- **Frontend:** `npm run typecheck` (0 errors); default-off build omits `Discovery-*` (59.52 kB gzip); enabled build emits lazy `Discovery-*.js` (24.11 kB gzip) + `Discovery-*.css` (4.63 kB gzip); 6-suite disjoint discovery (`ui=4, shell=11, perf=1, workplace=1, directory=1, discovery=3`); Playwright discovery **7/7 passed on Edge AND 7/7 passed on Chromium 1254** (0 `axe-core` WCAG 2.2 AA violations; 4 visually inspected synthetic screenshots in `frontend/test-results/discovery/`); Feature 005 Shell **49/49** and Feature 006 Directory **3/3** regressions passed.

## Next steps on integration

1. Linearize Alembic migrations when combining `feature/007-discover-providers` (`005_discover_providers`) and `feature/008-publish-doctor-inventory` (`005_publish_doctor_inventory`) so one becomes `006_*` (single head).
2. Implement and verify **`T025`** (wire live Feature 008 availability read adapter into `clinic_platform/catalog/search.py` and validate date filtering + earliest-time sorting).
3. Complete independent human reviews in [review.md](review.md) (`T024` / `SC-003`) before promotion/activation.
