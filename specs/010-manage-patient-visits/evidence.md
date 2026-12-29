# Verification evidence · 010 · Manage patient visits

**Branch** `feature/010-manage-patient-visits` · **Executed** 2026-12-29 · **Classification** Synthetic local verification only

## Environment and revision profile

| Field | Verified value |
| --- | --- |
| Stacked base revision | `1840df8` (`feature/009-reserve-and-move-visits`; `main` remains untouched at `a12de51` pending explicit merge approval) |
| Primary Alembic head | `008_manage_patient_visits` (`001` → `002` → `003` → `004_verify_clinic_directory` → `005_discover_providers` → `006_publish_doctor_inventory` → `007_reserve_and_move_visits` → `008_manage_patient_visits`; single linear head) |
| Rehearsal Alembic head (separate chain) | `004_privacy_restore` (`deployment/rehearsal/alembic`; single linear head, unchanged) |
| OpenAPI contract | `3.1.0`, valid YAML, 5 versioned ME/HELP paths composing 003 `/me`/`/auth/*` and 009 booking authority ([patient-visits.openapi.yml](contracts/patient-visits.openapi.yml)) |
| CI workflow | Valid YAML, 11 isolated Python/PG matrix suites (`baseline`, `001`, `002`, `003`, `004-grants`, `004-compat`, `006`, `007`, `008`, `009`, `010`) + 9 disjoint Playwright suites |
| Backend runtime | Python 3.12 (`caredesk-001-test-runner`), pytest, FastAPI, Pydantic, SQLAlchemy 2, psycopg 3, Alembic |
| Disposable PostgreSQL 16 targets | `caredesk-003-pg` (`caredesk-003-tests`), `caredesk-001-pg` (`caredesk-001-tests`), `caredesk-002-pg` (`caredesk-002-tests`) — internal Docker networks, zero published ports |
| Frontend runtime | Node.js, TypeScript, Vite 6.4.6, React 18, Playwright (Edge & Chromium 1254), axe-core WCAG 2.2 AA |
| Isolation controls | `PYTHON_DOTENV_DISABLED=1`, per-test isolated schemas and non-owner `runtime_<hex32>` roles (`NOBYPASSRLS`), forced PostgreSQL 16 RLS on both new tables (`support_tickets`, append-only `ticket_replies`), default-off flags `PATIENT_PORTAL_ENABLED` and `VITE_PATIENT_PORTAL_ENABLED` |

## Backend automated test suite results (11 disjoint suites)

| Suite | Environment / profile | Passed | Failed | Skipped | Duration |
| --- | --- | ---: | ---: | ---: | ---: |
| `tests/manage_patient_visits` (Feature 010) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 8 | 0 | 0 | 16.97 s |
| `tests/reserve_and_move_visits` (Feature 009 regression) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 12 | 0 | 0 | 39.13 s |
| `tests/publish_doctor_inventory` (Feature 008 regression) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 13 | 0 | 0 | 21.52 s |
| `tests/discover_providers` (Feature 007 regression) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 12 | 0 | 0 | 22.94 s |
| `tests/verify_clinic_directory` (Feature 006 regression) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 6 | 0 | 0 | 15.89 s |
| `tests/manage_workplace_grants` (Feature 004 grants regression, excl. compat) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 16 | 0 | 0 | 27.17 s |
| `tests/manage_workplace_grants/test_identity_compatibility.py` (Feature 004 compat) | Docker `caredesk-001-test-runner` on `caredesk-001-tests` (`caredesk-001-pg`, PG 16) | 3 | 0 | 0 | 11.95 s |
| `tests/secure_account_lifecycle` (Feature 003 regression) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 17 | 0 | 0 | 46.57 s |
| `tests/migrate_legacy_stores` (Feature 002 regression) | Docker `caredesk-001-test-runner` on `caredesk-002-tests` (`caredesk-002-pg`, PG 16) | 29 | 0 | 0 | 29.05 s |
| `tests/tenancy` (Feature 001 regression at head `008_manage_patient_visits`) | Docker `caredesk-001-test-runner` on `caredesk-001-tests` (`caredesk-001-pg`, PG 16) | 38 | 0 | 0 | 144.07 s |
| Baseline non-PG backend (`tests/` excluding all 9 PG feature dirs) | Local Python 3.12 (`PYTHON_DOTENV_DISABLED=1`) | 202 | 0 | 0 | 32.45 s |
| **Combined backend total** | | **356** | **0** | **0** | |

- `python -m compileall -q clinic_platform migrations main.py tests/manage_patient_visits`: **Exit 0**
- YAML validation (`.github/workflows/ci.yml`, `specs/010-manage-patient-visits/contracts/patient-visits.openapi.yml`) & Alembic heads check: **Exit 0** (`migrations -> ['008_manage_patient_visits']`, `rehearsal -> ['004_privacy_restore']`)
- Spec discovery (`.specify/scripts/python/check_prerequisites.py --json --require-tasks --include-tasks`): **Exit 0**

## Frontend build and Playwright verification results

| Check | Scope / configuration | Passed | Failed | Skipped | Notes |
| --- | --- | ---: | ---: | ---: | --- |
| `npm run typecheck` | `tsc --noEmit` | Pass | 0 | 0 | Zero TypeScript diagnostics |
| `npm run build` (default-off) | `VITE_PATIENT_PORTAL_ENABLED` unset | Pass | 0 | 0 | 1.78 s; `PatientPortal-*` excluded (`0` chunks); `index-qjpOlcYE.js` 59.52 kB gzip |
| `npm run build` (enabled) | `VITE_PATIENT_PORTAL_ENABLED=1` | Pass | 0 | 0 | 1.91 s; lazy `PatientPortal-cUjzB1vr.js` 26.51 kB gzip, `PatientPortal-CRmAL5CW.css` 4.58 kB gzip |
| Disjoint 9-suite discovery | Exact CI script (`ui=4, shell=11, perf=1, workplace=1, directory=1, discovery=3, schedule=1, booking=1, portal=1`) | Pass | 0 | 0 | Pairwise disjoint across all 9 Playwright suites |
| `playwright.patient-portal.config.ts` (Edge) | `frontend/patient-portal-tests/patient-visits.spec.ts` (`ar-EG` 320 px, `en-EG` 768 px & 1280 px) | 3 | 0 | 0 | 4.4 s; 0 WCAG 2.2 AA `axe-core` violations; forced-colors, `200%` text scaling & keyboard-only tabs passed |
| `playwright.patient-portal.config.ts` (Chromium 1254) | `frontend/patient-portal-tests/patient-visits.spec.ts` | 3 | 0 | 0 | 3.7 s; 0 WCAG 2.2 AA `axe-core` violations |
| `playwright.booking.config.ts` (Feature 009 regression, Chromium 1254) | `frontend/booking-tests/booking-authority.spec.ts` | 3 | 0 | 0 | 3.7 s; confirms `App.tsx` preserved Feature 009 booking mount when `VITE_PATIENT_PORTAL_ENABLED` is unset |

### Visually inspected synthetic screenshots (gitignored under `frontend/test-results/patient-portal/`)

| Scenario | Locale & viewport | Ignored local path | Visual verification |
| --- | --- | --- | --- |
| US1 + T13 guest slot → auth → locale switch + fee change → printable B03 receipt | `ar-EG` (RTL), `320×820` | `frontend/test-results/patient-portal/patient-visits-US1-T13-Ara-b82be--confirms-printable-receipt/portal-receipt-ar-EG-320.png` | CareDesk `.cd-shell` RTL layout, `<bdi dir="ltr">CD-1010202699</bdi>`, Cairo time `الأربعاء، ٣٠ ديسمبر ٢٠٢٦ · ٩:٠٠ ص`, `توقيت القاهرة · Africa/Cairo`, `٣٤٠ ج.م.`, Print button (`طباعة الإيصال`), zero horizontal overflow (`scrollWidth <= 320`) |
| US2 + T06 + T10 + T22 timeout recovery, keyboard tabs, P03 profile & AI-offline P13 support | `en-EG` (LTR), `1280×900` | `frontend/test-results/patient-portal/patient-visits-US2-T06-T10-b5e86-ect-support-with-AI-offline/portal-support-en-EG-1280.png` | Direct support card with explicit AI-offline & no-transcript-sharing notice, monospaced `HD-10102026AA`, distinct `Automatic acknowledgment — awaiting human support reply` banner & system timeline entry |
| US3 Scenario 3 account switch wiping prior review & blocking foreign `/visits/:id` | `en-EG` (LTR), `768×900` | `frontend/test-results/patient-portal/patient-visits-US3-Scenari-5a1ae--forced-colors-and-200-text/portal-account-switch-en-EG-768.png` | Privacy wipe banner (`Signed-in account changed...`), denied foreign visit card with zero Patient A leakage, clear recovery CTAs, zero overflow at `200%` font & forced-colors |

## Proof summary by requirement and scenario

| Verification area | Observed result |
| --- | --- |
| **Migrations, forced RLS & guarded downgrade (`T003`–`T005`, `FR-007`)** | Single linear head `008_manage_patient_visits`, clean `007 → 008 → 007 → 008` round-trip, forced RLS on `support_tickets` and append-only `ticket_replies` (update blocked by `protect_audit()`), direct runtime reads blocked (`DBAPIError`), downgrade refused when support rows exist, default-off omits `/me/appointments` and `/tickets`, `PatientPortalAccessFilter` redacts ticket IDs & query tokens. |
| **US1 · Guest selection → auth → live terms & printable receipt (`FR-001`, `FR-005`, `T13`)** | Guest chooses public slot on B01, registers/signs in via Feature 003 across validated same-origin return path (`validateReturnPath`), completes profile via `GET/PATCH /api/v1/me` (`If-Match` `412` verified), re-fetches live price & terms, announces old (`EGP 300`) and new (`EGP 340`) fee on change while resetting agreement checkbox and focusing alert, and commits once into printable B03 receipt (`Africa/Cairo` timezone & `@media print`). |
| **US2 · Timeout pending recovery, verified self visits & AI-offline support (`FR-002`, `FR-004`, `FR-006`, `T06`, `T10`, `T22`)** | Timeout stores subject-bound pending op without auto-retry; reopening `/me` or `/me/visits` either shows the single committed reference (reconciling pending state) or keeps an explicit pending banner with X30 lookup & direct support. `GET /api/v1/me/appointments` joins exclusively to active verified self `patients` (`user_id = actor`), excludes provisional walk-in rows, separates upcoming vs past with immutable historical fees, and paginates via subject/filter-bound HMAC cursors. P13 `/api/v1/tickets` runs with `app.state.graph is None` (AI offline), enforces idempotency replay/mismatch (`409`), `If-Match` (`412`), distinct auto-ack vs human reply, and clean patient closure. |
| **US3 · Account switch isolation & zero foreign history (`FR-003`, `FR-007`)** | Switching accounts wipes `caredesk_pending_op`, `caredesk_guest_selection`, CSRF and cached visits immediately; foreign `/visits/{id}` returns `404` with zero foreign data; foreign cursor returns `422`; foreign appointment on ticket creation returns `404`; foreign ticket read/reply/close returns `404`; staff audience denied `403` on `/me/appointments` and `/tickets`. |

## Explicit synthetic boundaries (not claimed certified)

1. **Bilingual human usability study (`SC-002`) & two independent authorised human reviewers (`T017` / `SC-003`)** — protocol prepared in [review.md](review.md) and left explicitly **OPEN** until executed and signed by real participants and two independent human reviewers.
2. **Programme Risk Register decisions (`D01`, `D03`, `D04`, `D05`), full Feature 013 staff support console, Feature 015 notifications, Feature 016 payment settlement, Feature 018 family delegation and production rollout approval** — remain separately governed outside synthetic local acceptance.
