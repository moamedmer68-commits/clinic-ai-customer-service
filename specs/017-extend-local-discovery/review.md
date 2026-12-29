# Feature 017 review & open gates

**Status:** Synthetic implementation verified · **Release / activation gates: OPEN**

## Automated checks passed

- Linear Alembic migration `015_extend_local_discovery` (`014 -> 015 -> 014 -> 015` on empty disposable PostgreSQL 16), forced RLS + zero direct runtime `SELECT` privileges, append-only `local_discovery_audit` via `protect_audit()`, and guarded downgrade refusing execution on non-empty tables.
- Ephemeral proximity (`POST /api/v1/directory/nearby`) and manual fallback (`GET /api/v1/directory/local-doctors`) across 20 allowed/denied/interrupted searches with zero retained precise visitor coordinates in DB, audit, URLs, or logs (`SC-002`).
- Branch payer effective dates validated in `Africa/Cairo` time with non-overlapping `[valid_from, valid_until]` advisory-locked trigger, explicit no-individual-coverage disclaimer, and expired-branch exclusion (`US2`).
- Conditional `021` published-only reviews hiding/refusing rating filters when withdrawn (`US3`).
- Negative-authority matrix (`401`/`403`/`404`/`412`) for branch insurance and approved coordinate management.
- Bilingual `G04 Nearby` UI (`ar-EG` RTL + `en-EG` LTR, forced `dir="ltr"` map viewport, keyboard pin-to-row focus sync, `320px`/`768px`/`1280px`, `200%` text zoom, `forced-colors: active`, `0` WCAG 2.2 AA `axe-core` violations, `0` `LocalDiscovery-*` chunks in default-off build).

## Explicitly OPEN human & programme gates (do not enable in production)

1. **Risk Register `D04`** — Formal retention and audit review sign-off.
2. **Risk Register `D09`** — Map tile vendor, geocoding, and location-privacy governance sign-off.
3. **Feature `024` activation gate** — Programme release readiness & rollout approval.
4. **Native Egyptian Arabic localization review** — Human review of `ar-EG` copy in `frontend/src/features/local-discovery/messages.ts`.
5. **Independent reviewer walkthroughs (`SC-003`)** — Two independent reviewers confirming primary outcomes and safe boundary behavior for Scenario 3 without exposing foreign data.
