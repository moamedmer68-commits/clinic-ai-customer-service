# Feature 017 verification evidence

**Date:** 2026-12-29 · **Branch:** `feature/017-extend-local-discovery` · **Base:** `origin/main` (`97fb359`) · **Worktree:** `.worktrees/017`

## 1. PostgreSQL 16 Backend & Migration Suite (`caredesk-001-test-runner:latest` on `caredesk-003-tests`)

| Check | Result |
| --- | --- |
| `python -m compileall -q main.py clinic_platform/local_discovery` | Passed (`0` errors, `PYTHONPYCACHEPREFIX=/tmp/pycache`) |
| YAML validation (`.github/workflows/ci.yml`, `specs/017-extend-local-discovery/contracts/local-discovery.openapi.yml`) | `YAML_OK` |
| `python -m pytest -q -p no:cacheprovider tests/extend_local_discovery tests/discover_providers` | **19 passed, 0 failed, 0 skipped** (`73.15s`) — Feature 017 (`7/7`), Feature 007 regressions (`12/12`) |

### Covered acceptance scenarios (`tests/extend_local_discovery/`)

- **Migration & RLS (`test_migrations.py`, `2/2`):**
  - Linear single Alembic head (`len(script.get_heads()) == 1`), `015_extend_local_discovery` down-revises `014_reconcile_clinic_payments`.
  - Verified `branches.lat`/`lon` paired null/range constraint.
  - Forced RLS (`relrowsecurity=True`, `relforcerowsecurity=True`) and zero direct runtime `SELECT` privileges across `insurance_providers`, `branch_insurance`, `reviews`, and `local_discovery_audit`.
  - Append-only `local_discovery_audit` via `protect_audit()` rejects `UPDATE` and `DELETE`.
  - Guarded downgrade raises `RuntimeError("Preserve Feature 017 ...")` when rows exist; clean round-trip `015 -> 014 -> 015` verified on an empty disposable database.
  - Default-off boundary returns `404` when `LOCAL_DISCOVERY_ENABLED` or `PROVIDER_DISCOVERY_ENABLED` is unset; `LocalDiscoveryAccessFilter` redacts paths, coordinates, query strings, and IDs to `/api/v1/[local-discovery]`.
- **US1 & SC-002 (`test_nearby_and_fallback.py`, `2/2`):**
  - Refused location access (`location_consent=false`) falls back cleanly to manual governorate/area browsing returning the same eligible verified practices (`mode="manual_area"`, `location_retained=False`, `distance_km=None`).
  - Consented ephemeral nearby search computes Haversine distances against approved published branch coordinates only, respects `radius_km`, rejects coordinates without consent (`422 consent_required`), and immediately hides unpublished clinics.
  - Across **20 allowed, denied, and interrupted searches**, zero high-precision visitor coordinates appear in PostgreSQL tables, `local_discovery_audit`, or captured application logs.
- **US2, US3 & Negative Authority (`test_insurers_and_ratings.py`, `3/3`):**
  - `GET /api/v1/directory/insurers` returns only active approved insurers.
  - Expiring agreement across two branches of Clinic A excludes the expired branch on `Africa/Cairo` today while including the active branch with `effective_from`, `effective_until`, `terms`, and explicit no-individual-coverage disclaimer; `visit_date` filtering validates branch terms on historical and future dates.
  - Advisory-locked non-overlapping `[valid_from, valid_until]` trigger rejects overlapping periods (`409 conflict`) and allows sequential renewal after ending the current period with `If-Match` (`412` on stale revision).
  - Conditional `021` reviews expose only `status='published'` completed-visit reviews (`404` indistinguishable for missing/unpublished doctors); pending/hidden/withdrawn reviews keep `ratings_available=False` and refuse `min_rating` (`422 ratings_unavailable`).
  - Negative authority matrix verified for branch insurance and approved coordinate management: `401` unauthenticated, `403` patient and non-manager staff, `404` foreign clinic owner and missing branch, `412` stale `If-Match` revision, `200`/`201` authorized manager/owner.

## 2. Bilingual Frontend & Accessibility (`G04 Nearby`)

| Check | Result |
| --- | --- |
| `npm run typecheck` (`tsc --noEmit`) | Passed (`0` errors) |
| Default-off production build (`npm run build` without `VITE_LOCAL_DISCOVERY_ENABLED`) | Passed — **`DEFAULT_OFF_CHUNKS=0`** (`0` `LocalDiscovery-*` chunks) |
| Opt-in production build (`VITE_LOCAL_DISCOVERY_ENABLED=1`, `VITE_PROVIDER_DISCOVERY_ENABLED=1`) | Passed — `LocalDiscovery-BbSKYJYS.css` (1.24 kB gzip), `LocalDiscovery-fr2XGRTb.js` (7.34 kB gzip) |
| Playwright Microsoft Edge (`CAREDESK_SHELL_EDGE=1`, `playwright.local-discovery.config.ts`, port `5217`) | **3 passed, 0 failed** (`8.9s`), **`0` WCAG 2.2 AA `axe-core` violations** across `320px` RTL (`ar-EG`), `768px` LTR (`en-EG`), `1280px` LTR (`en-EG`), `200%` text zoom, and `forced-colors: active` |
| Disjoint Playwright suite discovery (all 16 suites) | **`DISJOINT_OK`** (zero empty suites, zero overlapping specs) |

## 3. Open Gates

Risk Register `D04` & `D09`, Feature `024` activation gate, native Egyptian Arabic copy review, and two independent human reviewer walkthroughs (`SC-003`) remain OPEN in [review.md](review.md).
