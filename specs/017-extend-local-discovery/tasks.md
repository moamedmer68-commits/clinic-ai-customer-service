# Tasks: Extend local discovery (Feature 017 / CAT-02)

**Branch:** `feature/017-extend-local-discovery` · **Base:** `origin/main` (`97fb359`)

## Phase 1: Schema & Migration (`015_extend_local_discovery`)

- [x] `T001` Create `migrations/versions/015_extend_local_discovery.{py,sql,_downgrade.sql}` stacking linearly on `014_reconcile_clinic_payments`, verifying `branches.lat`/`lon` paired check, adding forced-RLS tables (`insurance_providers`, `branch_insurance`, `reviews`, `local_discovery_audit`), advisory-locked non-overlapping period trigger, `protect_audit()` immutability, restricted runtime function grants, and guarded downgrade.

## Phase 2: Backend Service, Routes & Log Redaction (`clinic_platform/local_discovery/`)

- [x] `T002` Implement `clinic_platform/local_discovery/service.py` with ephemeral Haversine proximity computation, manual area fallback, `Africa/Cairo` effective branch insurer projection with explicit no-individual-coverage disclaimer, conditional `021` published-only rating aggregation, and strict staff `directory.manage` authority checks.
- [x] `T003` Implement `clinic_platform/local_discovery/routes.py` exposing `POST /api/v1/directory/nearby`, `GET /api/v1/directory/insurers`, `GET /api/v1/directory/local-doctors`, `GET /api/v1/directory/doctors/{doctor_id}/reviews`, `POST /api/v1/clinics/{clinic_id}/branches/{branch_id}/insurance`, `POST /api/v1/clinics/{clinic_id}/branches/{branch_id}/coordinates`, and `LocalDiscoveryAccessFilter` coordinate/target redaction.
- [x] `T004` Mount Feature 017 default-off in `main.py` strictly behind `LOCAL_DISCOVERY_ENABLED=true` layered on `PROVIDER_DISCOVERY_ENABLED=true`.

## Phase 3: Bilingual Accessible Frontend (`G04 Nearby`)

- [x] `T005` Implement `frontend/src/features/local-discovery/{LocalDiscovery.tsx,api.ts,messages.ts,local-discovery.css}` using `.cd-shell` design tokens, Egyptian Arabic RTL & English LTR copy, explicit click-only location consent, manual governorate/area fallback, forced `dir="ltr"` map viewport with keyboard-focusable pin-to-row sync, unavailable map fallback, branch insurer effective dates + no-coverage-guarantee disclaimer, and conditional rating filter hidden when `ratings_available === false`.
- [x] `T006` Lazily mount `/nearby` behind `VITE_LOCAL_DISCOVERY_ENABLED=1` in `frontend/src/App.tsx`, add proxy allowlist in `frontend/vite.config.ts`, and add opt-in `/nearby` link in `frontend/src/features/search/Discovery.tsx` (zero `LocalDiscovery-*` chunks in default-off build).

## Phase 4: Verification, CI Wiring & Documentation

- [x] `T007` Write PostgreSQL 16 tests in `tests/extend_local_discovery/{conftest.py,test_migrations.py,test_nearby_and_fallback.py,test_insurers_and_ratings.py}` covering linear migration + guarded downgrade, 20 allowed/denied/interrupted searches with zero retained coordinates (`SC-002`), expiring branch insurance & `visit_date`, non-overlapping periods, withdrawn review hiding rating filter, and `401`/`403`/`404`/`412` negative authority.
- [x] `T008` Create dedicated Playwright suite (`frontend/playwright.local-discovery.config.ts` on port `5217`, `frontend/local-discovery-tests/local-discovery.spec.ts`) covering US1, US2, US3, `axe-core` WCAG 2.2 AA (`0` violations), `320px`/`768px`/`1280px`, `200%` zoom, and `forced-colors`.
- [x] `T009` Wire CI lane `'017'`, baseline ignore, Playwright step, and disjoint discovery check in `.github/workflows/ci.yml` and document in `docs/CI_CD.md`.
- [x] `T010` Author Spec Kit artifacts (`entry.md`, `tasks.md`, `contracts/local-discovery.openapi.yml`, `evidence.md`, `review.md`, `SESSION_HANDOFF.md`).

## Phase 5: Open Human & Programme Gates (Remain OPEN)

- [ ] `T011` Human approval gates: Risk Register `D04` & `D09` sign-off, Feature `024` activation review, native Egyptian Arabic localization sign-off, and two independent human reviewer walkthroughs (`SC-003`).
