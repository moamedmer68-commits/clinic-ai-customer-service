# Feature 007 verification evidence

**Date:** 2026-12-29 · **Branch:** `feature/007-discover-providers` · **Worktree:** `.worktrees/007` · **Base:** `f60827e` + governance `24efecb`

## Scope and authorization

Executed under [CareDesk Constitution 0.3.0](../../docs/master/OWNER_RATIFICATION_0.3.0.md) and [entry.md](entry.md) using synthetic PostgreSQL 16 data only. Feature 007 remains strictly **default-off** (`PROVIDER_DISCOVERY_ENABLED` unset, `VITE_PROVIDER_DISCOVERY_ENABLED` unset). Date filtering remains disabled (`503 availability_unavailable`) until live Feature 008 adapter wiring (`T025`) is integrated.

## Backend verification (PostgreSQL 16 + Python 3.12)

| Suite / Command | Result | Details |
| --- | --- | --- |
| `tests/discover_providers` (`caredesk-003-tests`, `-s`) | **10 passed, 0 failed, 0 skipped** | Restricted runtime role, 006 publication/withdrawal, missing fee withdrawal, namesake comparison, cursor binding/invalidation, log redaction, default-off routes, `005_discover_providers` downgrade & re-upgrade rollback |
| 50-query bilingual relevance benchmark (`test_relevance_performance.py`) | **50/50 top-five · `p95 = 16.49 ms`** | Real restricted CAT API against 10 synthetic clinics in PostgreSQL 16 (local target `<= 500 ms`; pilot traffic tier benchmark remains separate) |
| `tests/verify_clinic_directory` (`caredesk-003-tests`) | **6 passed, 0 failed, 0 skipped** | Feature 006 regression |
| Non-PG baseline (`pytest --ignore=...`) | **202 passed, 0 failed, 0 skipped** | Existing application, agent, and SQLite baseline |
| `python -m compileall`, CI & OpenAPI YAML parse, Alembic heads | **Passed** | `migrations -> ['005_discover_providers']`; `rehearsal -> ['004_privacy_restore']` |
| **Total Backend Verified** | **218 passed, 0 failed, 0 skipped** | 0 skips |

## Frontend, accessibility, and build verification

| Check | Result | Details |
| --- | --- | --- |
| `npm run typecheck` | **0 errors** | Clean TypeScript |
| Default-off `npm run build` | **Passed** | `index-qjpOlcYE.js` (59.52 kB gzip); `Discovery-*` omitted |
| Enabled `VITE_PROVIDER_DISCOVERY_ENABLED=1 npm run build` | **Passed** | Lazy `Discovery-DhyKZryG.js` (24.11 kB gzip) + `Discovery-Cz47-2gf.css` (4.63 kB gzip) |
| 6-suite disjoint Playwright discovery | **Passed** | `{ ui: 4, shell: 11, perf: 1, workplace: 1, directory: 1, discovery: 3 }` |
| `playwright.discovery.config.ts` (Edge) | **7 passed, 0 failed** | `search.spec.ts` (4), `compare.spec.ts` (1), `clinic-links.spec.ts` (1), 0 `axe-core` WCAG 2.2 AA violations |
| `playwright.discovery.config.ts` (Chromium 1254) | **7 passed, 0 failed** | 0 `axe-core` WCAG 2.2 AA violations; 320–1600px reflow (`ar-EG` & `en-EG`), forced colors, 200% font, print QR scan via `jsQR` |
| Feature 005 Shell regression (`npm run test:shell`, Edge) | **49 passed, 0 failed** | No regressions |
| Feature 006 Directory regression (`playwright.directory.config.ts`, Edge) | **3 passed, 0 failed** | No regressions |
| Reverse-proxy log boundary (`frontend/nginx.conf`) | **Verified** | `access_log off` on `/api/v1/directory/...` and `/search`; strips `Authorization`, `Cookie`, `X-API-Key`, `X-Staff-Review-Key`; `GET`-only |

## Rollback verification

- **Application flag rollback:** Unsetting `PROVIDER_DISCOVERY_ENABLED` unmounts all `/api/v1/directory/*` routes (`404`, verified in `tests/discover_providers/test_default_off.py`). Rebuilding without `VITE_PROVIDER_DISCOVERY_ENABLED=1` excludes `Discovery-*` chunks.
- **Database revision rollback:** Verified in `test_runtime_has_no_direct_grants_and_additive_revision_is_reversible`: `alembic downgrade 004_verify_clinic_directory` drops `catalog_current_previews()` cleanly without touching directory or audit tables (discovery routes fail closed with `503`), and `alembic upgrade 005_discover_providers` restores `200`.

## Integration & open gates

- **Alembic linearization note:** Both `feature/007-discover-providers` (`005_discover_providers`) and `feature/008-publish-doctor-inventory` (`005_publish_doctor_inventory`) currently branch directly off `004_verify_clinic_directory`. When integrating 007 and 008, renumber one revision to `006_*` to maintain a single linear Alembic head.
- **Open tasks:** `T024` (`SC-003` independent bilingual human walkthroughs in [review.md](review.md)) and `T025` (live Feature 008 read adapter integration before enabling public date filtering).
