# Verification evidence · 006 · Verify the clinic directory

**Branch** `feature/006-verify-clinic-directory` · **Executed** 2026-12-28 · **Classification** Synthetic local verification only

## Environment and revision profile

| Field | Verified value |
| --- | --- |
| Base revision | `e7d179c` (`main` — incorporates Features 001–005 and PostgreSQL CI isolation) |
| Directory / identity Alembic head | `004_verify_clinic_directory` (`001` → `002` → `003` → `004_verify_clinic_directory`; single linear head) |
| Rehearsal Alembic head (separate chain) | `004_privacy_restore` (`deployment/rehearsal/alembic`; single linear head, unchanged) |
| OpenAPI contract | `3.1.0`, valid YAML, 16 versioned ORG/ADM/CAT paths ([clinic-directory.openapi.yml](contracts/clinic-directory.openapi.yml)) |
| CI workflow | Valid YAML, 7 isolated Python/PG matrix suites (`baseline`, `001`, `002`, `003`, `004-grants`, `004-compat`, `006`) + 5 disjoint Playwright suites |
| Backend runtime | Python 3.12.16 (`caredesk-001-test-runner`), pytest 8.3.4, FastAPI, Pydantic, SQLAlchemy 2.0.38, psycopg 3.2.5, Alembic 1.14.1 |
| Disposable PostgreSQL 16 targets | `caredesk-003-pg` (`caredesk-003-tests`), `caredesk-001-pg` (`caredesk-001-tests`), `caredesk-002-pg` (`caredesk-002-tests`) — internal Docker networks, zero published ports |
| Frontend runtime | Node.js, TypeScript 5.7.2, Vite 6.4.6, React 18.3.1, Playwright 1.65.1 (Chromium & Edge), axe-core 4.14.1 |
| Isolation controls | `PYTHON_DOTENV_DISABLED=1`, per-test isolated schemas and non-owner `runtime_<hex32>` roles (`NOBYPASSRLS`), forced PostgreSQL 16 RLS on all 15 new tables, default-off flags `CLINIC_DIRECTORY_ENABLED` and `VITE_CLINIC_DIRECTORY_ENABLED` |

## Backend automated test suite results (disjoint selections)

| Suite | Environment / profile | Passed | Failed | Skipped | Duration |
| --- | --- | ---: | ---: | ---: | ---: |
| `tests/verify_clinic_directory` (Feature 006) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 6 | 0 | 0 | 11.32 s |
| `tests/manage_workplace_grants` (Feature 004 grants regression) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 16 | 0 | 0 | 20.35 s |
| `tests/manage_workplace_grants/test_identity_compatibility.py` (Feature 004 compat) | Docker `caredesk-001-test-runner` on `caredesk-001-tests` (`caredesk-001-pg`, PG 16) | 3 | 0 | 0 | 6.57 s |
| `tests/secure_account_lifecycle` (Feature 003 regression) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 17 | 0 | 0 | 32.94 s |
| `tests/migrate_legacy_stores` (Feature 002 regression) | Docker `caredesk-001-test-runner` on `caredesk-002-tests` (`caredesk-002-pg`, PG 16) | 29 | 0 | 0 | 27.23 s |
| `tests/tenancy` (Feature 001 regression at head `004_verify_clinic_directory`) | Docker `caredesk-001-test-runner` on `caredesk-001-tests` (`caredesk-001-pg`, PG 16) | 38 | 0 | 0 | 100.67 s |
| Baseline non-PG backend (`tests/` excluding all 5 PG feature dirs) | Docker `caredesk-001-test-runner` (`PYTHON_DOTENV_DISABLED=1`) | 202 | 0 | 0 | 30.90 s |
| **Combined backend total** | | **311** | **0** | **0** | |

## Frontend build and Playwright verification results

| Check | Scope / configuration | Passed | Failed | Skipped | Notes |
| --- | --- | ---: | ---: | ---: | --- |
| `npm run typecheck` | `tsc --noEmit` | Pass | 0 | 0 | Zero TypeScript diagnostics |
| `npm run build` (default-off) | `VITE_CLINIC_DIRECTORY_ENABLED` unset | Pass | 0 | 0 | 2.39 s; `Setup-*` excluded; `index-*.js` 59.51 kB gzip |
| `npm run build` (enabled) | `VITE_CLINIC_DIRECTORY_ENABLED=1` | Pass | 0 | 0 | 1.74 s; lazy `Setup-*.js` 12.53 kB gzip, `Setup-*.css` 3.69 kB gzip |
| Disjoint 5-suite discovery | `ui=4`, `shell=11`, `perf=1`, `workplace=1`, `directory=1` | Pass | 0 | 0 | Pairwise disjoint across all 5 Playwright configs |
| `playwright.directory.config.ts` (Feature 006) | `frontend/directory-tests/clinic-directory.spec.ts` (`ar-EG` 360 px & `en-EG` 1280 px) | 3 | 0 | 0 | Passed on Chromium (5.1 s / 3.0 s) & Edge (3.5 s); 0 WCAG 2.2 AA `axe-core` violations; 0 overflow |
| `playwright.workplace.config.ts` (Feature 004 regression) | `frontend/workplace-tests/workplace-grants.spec.ts` | 5 | 0 | 0 | 5.0 s |
| `playwright.shell.config.ts` (Feature 005 regression) | `frontend/shell-tests/` (11 files) | 49 | 0 | 0 | 20.0 s |
| `playwright.config.ts` (Legacy app UI regression) | `frontend/tests/` (4 files) | 19 | 0 | 2 | 13.8 s (2 opt-in skipped) |

### Classified synthetic screenshots (ignored under `frontend/test-results/clinic-directory/`)

| Scenario | Locale & viewport | Ignored local path | Visual verification |
| --- | --- | --- | --- |
| C06 public preview with namesake doctors + X31 quarantine | `ar-EG` (RTL), `360×900` | `frontend/test-results/clinic-directory/clinic-directory-public-pr-1c998-tines-ambiguous-X31-imports/preview-x31-ar-EG-360.png` | Distinct `<bdi dir="ltr">` IDs (`aaaa1111` vs `bbbb2222`), localized EGP (`٣٥٠٫٠٠ ج.م.`), X31 `ambiguous_doctor_name`, zero overflow |
| C01 draft application + A02 admin review confirmation | `en-EG` (LTR), `1280×900` | `frontend/test-results/clinic-directory/clinic-directory-applicant-0ad87-afe-denial-and-confirmation/admin-review-en-EG-1280.png` | 403 self-review denial recovery inside dialog, Cancel initial focus, approved status banner |
| X32 clinic isolation switch + staff continuity obligations | `en-EG` (LTR), `1280×900` | `frontend/test-results/clinic-directory/clinic-directory-X32-isola-32429-rving-staff-continuity-list/x32-continuity-en-EG-1280.png` | Immediate `New bookings stopped` & `Follow-up required` badges with Cairo-time table |

## Proof summary by requirement and scenario

| Verification area | Observed result |
| --- | --- |
| **Migrations & forced RLS (`T004`–`T006`)** | Single linear head `004_verify_clinic_directory`, clean `003 → 004 → 003 → 004` preserving `legacy_directory_probe`, forced RLS on all 15 new tables, direct runtime reads blocked (`DBAPIError`), downgrade refused when committed evidence exists. |
| **US1 · Independent review, namesake separation & branch manifest (`FR-001`, `FR-004`, `FR-006`, `SC-001`, `T01`, `T21`)** | Flag-off leaves routes unmounted (`404`). Quarantined files rejected (`409`). Draft/declined clinic grants zero workplace roles and stays off public preview (`404`). Self-review (`403`), affiliated super-admin (`403`), stale MFA (`403 mfa_required`) and stale `If-Match` (`412`) denied. Approving Branch 1 publishes only Branch 1 and verified Doctor 1 (excluding sibling Branch 2, pending namesake Doctor 2, licence numbers and source `file_id`s). Editing Branch 1 clears `approved_revision` and removes it from preview until re-reviewed. |
| **US2 · Multi-practice isolation, immutable EGP pricing, T02 & X31 (`FR-002`, `FR-005`, `FR-007`, `SC-002`, `T02`, `T13`)** | Editing follow-up service, EGP fee and practice portrait in Clinic A leaves Clinic B untouched. In-place pricing mutation rejected by DB trigger. Unassigned doctor fee edit denied (`403`) while `pricing_delegated=true` succeeds (`201`). Unapproved `telehealth` remote type rejected (`422`). Cross-clinic 15-min buffered overlap rejected (`409`) without foreign clinic disclosure while adjacent non-overlapping interval succeeds (`201`). X31 preview quarantines ambiguous namesakes, unassigned doctors and invalid hours into `directory_schedule_import_quarantine`. |
| **US3 · X32 isolation, suspension, licence lapse & continuity (`FR-003`, `FR-008`, `SC-003`, `X32`)** | Disabling `clinic.published` (X32) synchronously evicts Clinic A's cached preview (`cached_preview_count == 0`, `404`), transitions booked obligations to `follow_up_required`, preserves Clinic A staff continuity (`200`), blocks outsiders/foreign owners (`404`), and keeps Clinic B live (`200`). Full suspension, reopening guard and cached licence expiry behave identically. Audit outage fails closed (`503`) with zero mutation. |

## Explicit synthetic boundaries (not claimed certified)

1. **Two independent authorised human reviewers (`T017` / `SC-004`)** — walkthrough prepared in [review.md](review.md) and left explicitly **OPEN** until executed and signed by two real human reviewers.
2. **Programme Risk Register decisions (`D01`–`D05`), real malware scanning / object storage, production credential verification and downstream Feature 007/008 discovery/inventory activation** — remain separately governed outside synthetic local acceptance.
