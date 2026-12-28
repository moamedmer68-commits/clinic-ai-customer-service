# Verification evidence · 004 · Manage workplace grants

**Branch** `feature/004-manage-workplace-grants` · **Executed** 2026-12-28 · **Classification** Synthetic local verification only

## Environment and revision profile

| Field | Verified value |
| --- | --- |
| Integration baseline | `796b278` (`chore/integrate-001-002-003-005` — incorporates 001, 002, 003 and 005) |
| Directory / identity Alembic head | `003_workplace_grants` (`001_workplace_directory` → `002_secure_account_lifecycle` → `003_workplace_grants`; single linear head) |
| Rehearsal Alembic head (separate chain) | `004_privacy_restore` (`deployment/rehearsal/alembic`; single linear head, unchanged) |
| OpenAPI contract | `3.1.0`, valid YAML, 8 versioned TEAM endpoints ([workplace-grants.openapi.yml](contracts/workplace-grants.openapi.yml)) |
| Backend runtime | Python 3.12.16 (`caredesk-001-test-runner`), pytest 8.3.4, FastAPI, Pydantic, SQLAlchemy 2.0.38, psycopg 3.2.5, Alembic 1.14.1 |
| Disposable PostgreSQL 16 targets | `caredesk-003-pg` (`caredesk-003-tests`, `caredesk_003_test`), `caredesk-001-pg` (`caredesk-001-tests`, `caredesk_001_test`), `caredesk-002-pg` (`caredesk-002-tests`, `caredesk_002_test`) — all internal Docker networks, zero published ports, read-only credential mounts |
| Frontend runtime | Node.js, TypeScript 5.7.2, Vite 6.4.6, React 18.3.1, Playwright 1.65.1 (Chromium), axe-core 4.14.1 |
| Isolation controls | `PYTHON_DOTENV_DISABLED=1`, per-test isolated schemas and non-owner `runtime_<hex32>` roles (`NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS`), forced RLS on all 16 scoped/identity/grant tables, offline synthetic delivery adapter (`@example.invalid`), zero real credentials or outbound mail traffic |

## Backend automated test suite results (disjoint selections)

| Suite | Environment / profile | Passed | Failed | Skipped | Duration |
| --- | --- | ---: | ---: | ---: | ---: |
| `tests/manage_workplace_grants` (excluding `test_identity_compatibility.py`) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PostgreSQL 16) | 16 | 0 | 0 | 18.78 s |
| `tests/manage_workplace_grants/test_identity_compatibility.py` | Docker `caredesk-001-test-runner` on `caredesk-001-tests` (`caredesk-001-pg`, PostgreSQL 16) | 3 | 0 | 0 | 5.34 s |
| `tests/secure_account_lifecycle` (Feature 003 regression) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PostgreSQL 16) | 17 | 0 | 0 | 21.36 s |
| `tests/migrate_legacy_stores` (Feature 002 regression) | Docker `caredesk-001-test-runner` on `caredesk-002-tests` (`caredesk-002-pg`, PostgreSQL 16) | 29 | 0 | 0 | 23.22 s |
| `tests/tenancy` (Feature 001 regression upgraded to `003_workplace_grants`) | Docker `caredesk-001-test-runner` on `caredesk-001-tests` (`caredesk-001-pg`, PostgreSQL 16) | 38 | 0 | 0 | 84.46 s |
| Baseline non-PG backend suite (`tests/` excluding `tenancy`, `migrate_legacy_stores`, `secure_account_lifecycle`, `manage_workplace_grants`) | Docker `caredesk-001-test-runner` (`PYTHON_DOTENV_DISABLED=1`) | 202 | 0 | 0 | 34.51 s |
| **Combined backend total** | | **305** | **0** | **0** | |

## Frontend build and Playwright verification results

| Check | Scope / configuration | Passed | Failed | Skipped | Notes |
| --- | --- | ---: | ---: | ---: | --- |
| `npm run typecheck` | `tsc --noEmit` | Pass | 0 | 0 | Zero TypeScript diagnostics |
| `npm run build` (default-off) | `VITE_WORKPLACE_GRANTS_ENABLED` unset | Pass | 0 | 0 | 1.75 s; `Team-*` chunk excluded; `index-*.js` 59.51 kB gzip, `index-*.css` 5.25 kB gzip |
| `npm run build` (enabled) | `VITE_WORKPLACE_GRANTS_ENABLED=1` | Pass | 0 | 0 | 1.69 s; lazy `Team-*.js` 15.20 kB gzip, `Team-*.css` 4.12 kB gzip |
| `playwright.workplace.config.ts` | `frontend/workplace-tests/workplace-grants.spec.ts` (`ar-EG` & `en-EG`, 360 px & 1280 px) | 5 | 0 | 0 | 6.4 s; 0 `axe-core` WCAG 2.2 AA violations; 0 horizontal overflow; zero proof/CSRF in browser storage |
| `playwright.shell.config.ts` (Feature 005 regression) | `frontend/shell-tests/` (11 files) | 49 | 0 | 0 | 20.2 s; full Feature 005 regression clean |
| Disjoint suite discovery (`--list`) | `test:ui` (21 / 4 files) · `test:shell` (49 / 11 files) · `workplace` (5 / 1 file) | Pass | 0 | 0 | Pairwise disjoint across all three Playwright configs |

> [!NOTE]
> The Feature 004 browser suite lives in its own disjoint configuration (`frontend/playwright.workplace.config.ts` → `frontend/workplace-tests/workplace-grants.spec.ts`) rather than under `frontend/shell-tests/` so Feature 005's 49-test disjoint shell suite remains intact and independently runnable.

### Classified synthetic browser screenshots (ignored under `frontend/test-results/`)

| View / scenario | Locale & viewport | Ignored local path | Visual verification |
| --- | --- | --- | --- |
| I06 invitee preview before acceptance | `ar-EG` (RTL), `360×850` | `frontend/test-results/workplace-grants/workplace-grants-exact-rec-8e306-out-replay-and-accepts-once/review-ar-EG-360.png` | Verified clinic, branch, role, Cairo-time expiry, safe empty state, Accept/Decline actions, zero overflow |
| C05 branch manager team panel (RTL narrow) | `ar-EG` (RTL), `360×900` | `frontend/test-results/workplace-grants/workplace-grants-branch-ma-bffcf-hoose-raised-roles-in-ar-EG/team-ar-EG.png` | Verified scoped breadcrumb, bounded receptionist-only role ceiling, members, invitations, zero overflow |
| C05 branch manager team panel (LTR wide) | `en-EG` (LTR), `1280×900` | `frontend/test-results/workplace-grants/workplace-grants-branch-ma-4f251-hoose-raised-roles-in-en-EG/team-en-EG.png` | Verified two-column layout, brand header, bounded form, members, invitations |
| C05 owner elevated approval & success feedback | `en-EG` (LTR), `1280×900` | `frontend/test-results/workplace-grants/workplace-grants-owner-rev-cfdf3-nd-approves-when-authorised/owner-approval-en-EG.png` | Verified 403 denial recovery, confirmation dialog focus, approved transition to `Pending` with status banner |

## Requirement, concurrency and audit reconciliation proof summary

| Verification area | Observed result |
| --- | --- |
| **Migrations & forced RLS (`T004`–`T007`)** | Verified single linear head `003_workplace_grants`, clean `002 → 003 → 002 → 003` cycle preserving `legacy_grant_probe`, forced RLS enabled on `invitations`, `workplace_verified_recipients` and `workplace_command_receipts`, direct `runtime` table reads rejected (`DBAPIError`), and downgrade guard refusing rollback when committed grant/audit state exists. |
| **Staff cookie & flag-off isolation (`T008`)** | With `WORKPLACE_GRANTS_ENABLED=false`, legacy named bearer on `/api/v1/me/workplaces` succeeded (`200`), staff cookie was rejected (`401`), and Feature 004 routes (`/api/v1/invitations/preview`, `/api/v1/clinics/{id}/members`) were unmounted (`404`). With flag on, verified MFA staff cookie matched legacy bearer scope, mixed cookie+Authorization header failed (`401`), patient/platform/no-MFA cookies failed (`401`), and revoking `user_roles` immediately returned `404` on roster and `[]` on `/me/workplaces`. |
| **US1 · Exact recipient, preview, decline, expiry & outages (`FR-001`, `FR-004`, `FR-005`, `FR-008`)** | Owner invite returned `201` with zero email/proof leak (`Cache-Control: no-store`, TTL `≤ 86400 s`). Wrong staff got indistinguishable `404` (no clinic ID leak); patient got `401`/`403`; unverified/patient recipients rejected; 25-hour expired invite returned `410`; revoked email binding denied; revoked inviter denied at acceptance; resend atomically revoked prior proof and issued new proof; decline prevented later acceptance (`409`); unavailable delivery adapter and blocked `audit_logs` insert both failed closed (`503`) leaving zero invites or grants. |
| **US1 · 20 paired races & ambiguous-retry reconciliation (`SC-002`)** | All **20 / 20** paired concurrent acceptances produced strictly `[200, 409]`, reconciling **20** accepted invitations, **20** `workplace_accept` allow audits, **20** `workplace_accept` deny audits, and exactly **1** surviving grant per valid invite. Retrying `POST /invitations/accept` with the same `Idempotency-Key` + same proof returned the verified `200` outcome with still `1` grant; reusing the key on a second invite returned `409`; replaying the consumed proof with a new key returned `409`. |
| **US2 · Manager ceiling, permission intersection & independent approval (`FR-002`, `FR-006`, `T14`, `T21`)** | East manager failed on West (`404`), `clinic_manager` (`403`) and `doctor` (`403`); receptionist `dual` failed on East (`403`); all 4 denials reconciled in `audit_logs` (`["forbidden", "forbidden", "forbidden", "not_found"]`) with `actor_id` set and `resource_id IS NULL`. Owner in Clinic A working as doctor in Clinic B had zero manager/edit/list authority in Clinic B (`403`/`404`). `clinic_manager` and clinic-wide `clinic_owner` invitations started `awaiting_approval` with zero mail delivered; self-approval (`403`), manager (`403`), foreign owner (`404`) and >15-min stale MFA (`403 mfa_required`) were denied; fresh-MFA independent owner approval released proof idempotently. Stale `If-Match` failed `412`. |
| **US3 · Final-owner protection, withdrawal & second-replica handoffs (`FR-003`, `FR-007`, `T09`, `A04`)** | Two owners racing to revoke their own `clinic_owner` grant produced `[200, 409]` with `1` active owner remaining. Approved clinic-wide owner transfer handed ownership cleanly to invitee + remaining owner. Suspending dual-clinic receptionist in Clinic A immediately denied Clinic A roster (`404`) while preserving Clinic B (`200`). Second PostgreSQL pool (`replica`) immediately denied `download`, `stream` and `job` `check_access` checkpoints for Clinic A while Clinic B remained `allowed: true`. Platform-audience session was denied clinic reads/writes (`401`/`403`) and `/api/v1/admin/users` is absent from OpenAPI. |

## Explicit synthetic boundaries (not claimed certified)

1. **Two independent authorised human reviewers (`T024` / `SC-003`)** — walkthrough prepared in [review.md](review.md) and left explicitly **OPEN** until two real independent human reviewers execute and sign it.
2. **Downstream integrations (`T020` / `A04`)** — real streaming/export/background-job subsystems and ADM platform account suspension writers belong to later features and remain explicitly pending; verified here through the live `check_access` authority boundary and A04 non-overlap tests.
3. **Production mail delivery, real identity verification, legal compliance and programme D02 / D04 approvals** — remain separately governed outside synthetic local acceptance.
