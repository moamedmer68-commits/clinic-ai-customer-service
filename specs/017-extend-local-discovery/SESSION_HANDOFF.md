# Feature 017 session handoff

**2026-12-29** · `feature/017-extend-local-discovery` · base `origin/main` (`97fb359`) · worktree `.worktrees/017` (`main` untouched)

## Status summary

- **Tasks:** **10 of 11 complete** (`T001`–`T010`). **`T011` (Risk Register `D04`/`D09`, Feature `024` activation gate, native Egyptian Arabic localization review, and two independent human reviewer walkthroughs `SC-003`) remains explicitly OPEN** in [review.md](review.md).
- **Default-off boundary:** Backend mounts only when `LOCAL_DISCOVERY_ENABLED=true` layered on `PROVIDER_DISCOVERY_ENABLED=true` in `main.py` with `LocalDiscoveryAccessFilter` coordinate/target redaction. Frontend lazy bundle (`LocalDiscovery-*.js`, `LocalDiscovery-*.css`) mounts only when `VITE_LOCAL_DISCOVERY_ENABLED=1` and is 100% excluded (`0` chunks) from default-off production builds.
- **Linear Alembic coordination:** `015_extend_local_discovery` stacks linearly on `014_reconcile_clinic_payments`, and `tests/extend_local_discovery/test_migrations.py` checks `len(script.get_heads()) == 1` so Feature `018` can stack cleanly on top without editing Feature `017` tests.

## Delivered artefacts

- **Migration (`015_extend_local_discovery`):** `migrations/versions/015_extend_local_discovery.{py,sql,_downgrade.sql}`.
- **Backend (`clinic_platform/local_discovery/`):** `__init__.py`, `service.py`, `routes.py`, mounted default-off in `main.py`.
- **Bilingual UI (`G04 Nearby`):** `frontend/src/features/local-discovery/{LocalDiscovery.tsx,api.ts,messages.ts,local-discovery.css}`, lazily mounted in `frontend/src/App.tsx`, proxied in `frontend/vite.config.ts`, and opt-in linked from `frontend/src/features/search/{Discovery.tsx,messages.ts}`.
- **Tests, CI & Spec Kit docs:** `tests/extend_local_discovery/{__init__.py,conftest.py,test_migrations.py,test_nearby_and_fallback.py,test_insurers_and_ratings.py}`, `frontend/playwright.local-discovery.config.ts`, `frontend/local-discovery-tests/local-discovery.spec.ts`, `.github/workflows/ci.yml` (lane `'017'`), `docs/CI_CD.md`, and `specs/017-extend-local-discovery/{entry.md,tasks.md,contracts/local-discovery.openapi.yml,evidence.md,review.md,SESSION_HANDOFF.md}`.

## Verified evidence snapshot (full details in [evidence.md](evidence.md))

- **PostgreSQL 16 backend:** **19 passed, 0 failed, 0 skipped** — Feature 017 (`7/7`), Feature 007 regressions (`12/12`), `compileall` (`0` errors), CI & OpenAPI YAML validation (`YAML_OK`).
- **Frontend & Browser:** `npm run typecheck` (`0` errors), default-off build (`0` `LocalDiscovery-*` chunks), opt-in build (`LocalDiscovery-fr2XGRTb.js` 7.34 kB gzip, `LocalDiscovery-BbSKYJYS.css` 1.24 kB gzip), 16-suite disjoint Playwright discovery (`DISJOINT_OK`), Microsoft Edge Playwright suite (`3/3`, `0` WCAG 2.2 AA `axe-core` violations, `320px`/`768px`/`1280px`, `200%` text zoom, `forced-colors: active`).

## Local rollback procedure

1. Unset `LOCAL_DISCOVERY_ENABLED` on the API and rebuild the frontend without `VITE_LOCAL_DISCOVERY_ENABLED=1` (all Feature 017 endpoints return `404` and `LocalDiscovery-*` chunks are absent).
2. Preserve committed branch insurance, review, and audit records. Run guarded downgrade `alembic downgrade 014_reconcile_clinic_payments` only on an empty disposable database.
