# Phase 8 — verification and release gate (2026-12-12)

Status: IN PROGRESS; production release blocked. The owner authorized starting
Phase 8 and recording unfinished work as gaps, not waiving release criteria.
See [GAPS.md](GAPS.md) for the open risks and closure evidence.

| Gate | Result | Evidence |
|---|---|---|
| Python suite | PASS | 166 passed, 2 existing LangGraph deprecation warnings |
| Dependencies | PASS | pip check: no broken requirements |
| Compile | PASS | compileall of API, UI, support, tools and deployment |
| Compose syntax | PASS | docker compose config --quiet exit 0 |
| Frontend production build | PASS | npm run build (TypeScript + Vite) |
| Browser tests | PASS for mocked suite | 10 passed; 1 real-backend test skipped without configured synthetic credentials |
| Transactional tests after CI parameterization | PASS locally | 4 SQLite cases passed |
| PostgreSQL integration | PENDING | Docker engine unavailable locally; CI now includes isolated PostgreSQL 16 |
| Backend/frontend image builds | PENDING | CI jobs configured; local Docker engine unavailable |
| Hosted CI | PENDING | Verify the result of the pushed revision |
| Live Gemini tool calling | BLOCKED | Last observed HTTP 504; no live end-to-end pass |
| Owner UI visual approval | PENDING | Arabic/English responsive automated tests are not owner approval |
| Staging deploy, restart, load/security, backup/restore, rollback | PENDING | No approved staging target or complete operational controls |
| Production release | BLOCKED | Open high-priority gaps, no release approval |

## CI improvements

GitHub Actions now provisions a disposable PostgreSQL service, reruns the
transactional booking suite against PostgreSQL in isolated generated schemas,
and builds/tests the React frontend on Chromium, followed by a frontend image
build. The real-backend browser test remains opt-in; no live Gemini key or
actual patient data is used in CI. The PostgreSQL test target is restricted to
a dedicated local caredesk_ci database. Hosted CI results must be checked
before marking those gates passed.

## Staging sequence (not executed)

1. Close the release-blocking security, data and ownership gaps; nominate
   owners and approve an isolated hosting target and TLS configuration.
2. Build immutable images from a verified commit; provision dedicated staging
   storage and synthetic data only. Keep secret values outside Git.
3. Verify readiness, patient authorization, bilingual browser flows, staff
   permissions, SQL migration and concurrent bookings; exercise a live Gemini
   synthetic request and staffed support channel.
4. Rehearse restart, backup restoration, rollback, alerts and load/security checks.
5. Record evidence and obtain explicit approval before any real-patient release.

No real data has been migrated, no production service has been deployed, and
no external notifications or destructive retention actions have been enabled.


## Continuation — hosted CI and real browser/auth acceptance

Hosted CI for commit 80a44c8 completed successfully:
https://github.com/moamedmer68-commits/clinic-ai-customer-service/actions/runs/48985097545
Both jobs passed; Python 169 passed (3 warnings), browser 10 passed and 1 opt-in
skipped. PostgreSQL 16 service tests and both backend/frontend container builds
passed. Local Docker Engine remains unavailable. Staging cutover is still open.

Added deployment/verify_browser_backend.py and an opt-in browser test which
creates two synthetic accounts through the actual local FastAPI service and
checks account isolation, login, logout and revoked sessions. It uses disposable
temporary SQLite data and disables Gemini; the isolated test passed locally
(1 passed, 4.1 seconds). The new runner is included in CI; this revision's
hosted CI result is not yet verified. Latest live Gemini smoke retry failed
with GoogleAPIError before the structured-output pass marker. No live model
acceptance is claimed. Owner UI acceptance, staging, recovery rehearsal and
production release remain open.


## Continuation — isolated staging and recovery
CI run 48997183548 for 00ab70a passed both jobs, including the real browser/auth backend check. The new local recovery rehearsal passed for five SQLite stores and two synthetic source files, including 2,960 appointment slots, and rejected a corrupted backup and an existing restore target. The isolated staging Compose config and script compilation passed. New hosted staging job covers PostgreSQL import, proxy authentication, API restart and PostgreSQL dump/restore to a separate database. Actual hosted staging result remains pending; Docker Engine is unavailable locally. See [STAGING_RECOVERY.md](STAGING_RECOVERY.md). No real data or system settings changed.


### Continuation — staging evidence and staff security
Hosted CI run 48998174914 for e6e2612 passed all jobs, including disposable PostgreSQL staging import of 2,960 synthetic slots, frontend proxy authentication, API restart/persistence and database dump/restore. Named staff accounts, three backend-enforced roles, revocable hashed sessions, identity audit, staff login throttling and admin-only per-process metrics added. Local full Python suite 167 passed (two existing warnings), focused staff backend 3 passed, mocked staff browser suite 2 passed. See docs/STAFF_SECURITY.md. New revision hosted CI pending. Legacy mode retained for backward-compatible local demos; named rollout, production security/privacy, centralized alerting and real-data deployment remain open. No machine settings or existing .env changed.
