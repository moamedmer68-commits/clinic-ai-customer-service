# Verification evidence · 009 · Reserve, move and cancel visits

**Branch** `feature/009-reserve-and-move-visits` · **Executed** 2026-12-29 · **Classification** Synthetic local verification only

## Environment and revision profile

| Field | Verified value |
| --- | --- |
| Base revision | `a12de51` (`main` — integrated Features 001–008 + Governance 0.3.0 + T025 live availability) |
| Primary Alembic head | `007_reserve_and_move_visits` (`001` → `002` → `003` → `004_verify_clinic_directory` → `005_discover_providers` → `006_publish_doctor_inventory` → `007_reserve_and_move_visits`; single linear head) |
| Rehearsal Alembic head (separate chain) | `004_privacy_restore` (`deployment/rehearsal/alembic`; single linear head, unchanged) |
| OpenAPI contract | `3.1.0`, valid YAML, 9 versioned APT/X30 endpoints ([booking-authority.openapi.yml](contracts/booking-authority.openapi.yml)) |
| CI workflow | Valid YAML, 10 isolated Python/PG matrix suites (`baseline`, `001`, `002`, `003`, `004-grants`, `004-compat`, `006`, `007`, `008`, `009`) + 8 disjoint Playwright suites |
| Backend runtime | Python 3.12 (`caredesk-001-test-runner`), pytest, FastAPI, Pydantic, SQLAlchemy 2, psycopg 3, Alembic |
| Disposable PostgreSQL 16 targets | `caredesk-003-pg` (`caredesk-003-tests`), `caredesk-001-pg` (`caredesk-001-tests`), `caredesk-002-pg` (`caredesk-002-tests`) — internal Docker networks, zero published ports |
| Frontend runtime | Node.js, TypeScript, Vite 6.4.6, React 18, Playwright (Edge & Chromium 1254), axe-core WCAG 2.2 AA |
| Isolation controls | `PYTHON_DOTENV_DISABLED=1`, per-test isolated schemas and non-owner `runtime_<hex32>` roles (`NOBYPASSRLS`), forced PostgreSQL 16 RLS on all 5 new tables (`clinic_patients`, `appointments`, `appointment_history`, `idempotency_keys`, `outbox_events`), default-off flags `BOOKING_AUTHORITY_ENABLED` and `VITE_BOOKING_AUTHORITY_ENABLED` |

## Backend automated test suite results (10 disjoint suites)

| Suite | Environment / profile | Passed | Failed | Skipped | Duration |
| --- | --- | ---: | ---: | ---: | ---: |
| `tests/reserve_and_move_visits` (Feature 009) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 12 | 0 | 0 | 37.10 s |
| `tests/publish_doctor_inventory` (Feature 008 regression) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 13 | 0 | 0 | 17.29 s |
| `tests/discover_providers` (Feature 007 regression) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 12 | 0 | 0 | 18.80 s |
| `tests/verify_clinic_directory` (Feature 006 regression) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 6 | 0 | 0 | 11.27 s |
| `tests/manage_workplace_grants` (Feature 004 grants regression, excl. compat) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 16 | 0 | 0 | 19.53 s |
| `tests/manage_workplace_grants/test_identity_compatibility.py` (Feature 004 compat) | Docker `caredesk-001-test-runner` on `caredesk-001-tests` (`caredesk-001-pg`, PG 16) | 3 | 0 | 0 | 10.49 s |
| `tests/secure_account_lifecycle` (Feature 003 regression) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 17 | 0 | 0 | 35.27 s |
| `tests/migrate_legacy_stores` (Feature 002 regression) | Docker `caredesk-001-test-runner` on `caredesk-002-tests` (`caredesk-002-pg`, PG 16) | 29 | 0 | 0 | 24.95 s |
| `tests/tenancy` (Feature 001 regression at head `007_reserve_and_move_visits`) | Docker `caredesk-001-test-runner` on `caredesk-001-tests` (`caredesk-001-pg`, PG 16) | 38 | 0 | 0 | 112.57 s |
| Baseline non-PG backend (`tests/` excluding all 8 PG feature dirs) | Local Python 3.12 (`PYTHON_DOTENV_DISABLED=1`) | 202 | 0 | 0 | 30.88 s |
| **Combined backend total** | | **348** | **0** | **0** | |

- `python -m compileall -q clinic_platform migrations main.py tests/reserve_and_move_visits`: **Exit 0**
- YAML validation (`.github/workflows/ci.yml`, `specs/009-reserve-and-move-visits/contracts/booking-authority.openapi.yml`) & Alembic heads check: **Exit 0** (`migrations -> ['007_reserve_and_move_visits']`, `rehearsal -> ['004_privacy_restore']`)
- Spec discovery (`.specify/scripts/python/check_prerequisites.py --require-spec --json`): **Exit 0**

## Frontend build and Playwright verification results

| Check | Scope / configuration | Passed | Failed | Skipped | Notes |
| --- | --- | ---: | ---: | ---: | --- |
| `npm run typecheck` | `tsc --noEmit` | Pass | 0 | 0 | Zero TypeScript diagnostics |
| `npm run build` (default-off) | `VITE_BOOKING_AUTHORITY_ENABLED` unset | Pass | 0 | 0 | 1.67 s; `Booking-*` excluded (`0` chunks); `index-qjpOlcYE.js` 59.52 kB gzip |
| `npm run build` (enabled) | `VITE_BOOKING_AUTHORITY_ENABLED=1` | Pass | 0 | 0 | 1.69 s; lazy `Booking-CGSeuOTy.js` 13.43 kB gzip, `Booking-VuJ34tSL.css` 4.04 kB gzip |
| Disjoint 8-suite discovery | Exact CI script (`ui=4, shell=11, perf=1, workplace=1, directory=1, discovery=3, schedule=1, booking=1`) | Pass | 0 | 0 | Pairwise disjoint across all 8 Playwright suites |
| `playwright.booking.config.ts` (Edge) | `frontend/booking-tests/booking-authority.spec.ts` (`ar-EG` 320 px, `en-EG` 768 px & 1280 px) | 3 | 0 | 0 | 3.8 s; 0 WCAG 2.2 AA `axe-core` violations; forced-colors, `200%` text scaling & Escape focus restore passed |
| `playwright.booking.config.ts` (Chromium 1254) | `frontend/booking-tests/booking-authority.spec.ts` | 3 | 0 | 0 | 3.4 s; 0 WCAG 2.2 AA `axe-core` violations |
| `playwright.scheduling.config.ts` (Feature 008 regression, Chromium 1254) | `frontend/scheduling-tests/publish-doctor-inventory.spec.ts` | 3 | 0 | 0 | 3.8 s; confirms `/book/review` ordering preserved `/book/:offering` |
| `playwright.shell.config.ts` (Feature 005 regression, Edge) | `frontend/shell-tests/` (11 files) | 49 | 0 | 0 | 24.7 s; zero regressions |

### Visually inspected synthetic screenshots (gitignored under `frontend/test-results/booking/`)

| Scenario | Locale & viewport | Ignored local path | Visual verification |
| --- | --- | --- | --- |
| US1 B02 review → lost response → X30 lookup → B03 receipt | `ar-EG` (RTL), `320×820` | `frontend/test-results/booking/booking-authority-US1-Arab-ce031-okup-without-double-booking/booking-receipt-ar-EG-320.png` | CareDesk `.cd-shell` RTL layout, `<bdi dir="ltr">CD-9091234567</bdi>`, Cairo time `الأربعاء، ٣٠ ديسمبر ٢٠٢٦ · ٩:٠٠ ص`, localized EGP `٣٠٠ ج.م.`, zero horizontal overflow (`scrollWidth <= 320`), 48 px touch buttons |
| US2 B05 move comparison & conflict preservation | `en-EG` (LTR), `1280×900` | `frontend/test-results/booking/booking-authority-US2-Engl-12260-n-commits-successor-cleanly/booking-move-conflict-en-EG-1280.png` | Red error banner confirming original visit preservation at original price, balanced Current vs New comparison cards, selected slot highlight, crisp primary/secondary actions |
| US3 B06 cancel confirmation dialog after expired hold & policy change | `en-EG` (LTR), `768×900` | `frontend/test-results/booking/booking-authority-US3-expi-e4b53-e-confirm-with-dialog-focus/booking-cancel-dialog-en-EG-768.png` | Native `<dialog>` centered over backdrop scrim, safe `Keep visit` initial focus, danger `Confirm cancellation` button, clean Escape focus restore, zero overflow under forced-colors & `200%` text scaling |

## Proof summary by requirement and scenario

| Verification area | Observed result |
| --- | --- |
| **Migrations, forced RLS & guarded downgrade (`T003`–`T005`, `FR-008`)** | Single linear head `007_reserve_and_move_visits`, clean `006 → 007 → 006 → 007` round-trip, forced RLS on all 5 new tables, direct runtime reads blocked (`DBAPIError`), downgrade refused when committed booking rows exist, default-off routes return `404` when `BOOKING_AUTHORITY_ENABLED` is unset, `BookingAccessFilter` redacts appointment/patient/key identifiers from logs. |
| **US1 · Single authority, 100-claim race, replay & X30 lookup (`FR-001`, `FR-004`, `FR-005`, `FR-008`, `SC-001`, `SC-002`, `T03`, `T06`)** | Online, phone, walk-in (with provisional `clinic_patients`), and assisted bookings share one PostgreSQL 16 transaction domain; `schedule_public_slots` and `schedule_live_next_times` subtract blocking appointments live. In **100 concurrent claims** across online and desk channels, **exactly 1 winner (`201`)** commits and **99 receive generic `409`** with zero foreign data disclosure. Same-key replay returns the exact committed receipt (`replayed=true`); payload mismatch under same key returns `409`; `POST /api/v1/operations/lookup` returns the committed receipt for the caller and indistinguishable `404` for unrelated actors. |
| **US2 · Atomic move & 100 mid-transaction failures (`FR-002`, `FR-006`, `SC-001`, `SC-002`, `T07`)** | Identical-slot, cross-branch and cross-service moves rejected (`422` / `409`). Stale `If-Match` returns `412`. Competing claim on target slot preserves original. Across **100 mid-move injected failures** between retiring original and inserting successor, **0 originals lost** — original remains `confirmed` with unchanged `amount_minor`, `version` and `appointment_history` and 0 orphan successors. Clean atomic move links exactly 1 `previous_id` successor. |
| **US3 · Holds, expiry boundary, grant revocation & changed terms (`FR-003`, `FR-006`, `FR-007`, `T05`)** | 5-minute hold confirms before expiry (`200`) and rejects at/after expiry (`410 expired` with fresh `current_terms`, transitioning hold to `expired` with history/outbox). Stale foreign hold is cleaned cleanly before capacity check; simulated cleanup unavailability fails closed (`503`). Revoking staff workplace grant denies subsequent mutations (`404`). Price or `policy_version` changes before confirm/cancel return `409 terms_changed` with fresh `current_terms`. Free unpaid cancellation records reason and replay-after-cancel reflects current `cancelled` status. |
| **AI-offline independence & latency (`SC-001`, `SC-002`, `T10`)** | With provider credentials absent/unreachable, 60 write commands (book, reschedule, cancel) completed directly through the booking authority at **`p95 = 12.73 ms <= 750 ms`** and **`p99 = 31.33 ms <= 1500 ms`**. |

## Explicit synthetic boundaries (not claimed certified)

1. **Two independent authorised human reviewers (`T020` / `SC-003`)** — walkthrough prepared in [review.md](review.md) and left explicitly **OPEN** until executed and signed by two real human reviewers (including a native Egyptian Arabic reviewer).
2. **Programme Risk Register decisions (`D03`, `D04`, `D05`), downstream Feature 010 patient review/dashboard, Feature 012 attendance, Feature 016 payment capture/refunds and production rollout approval** — remain separately governed outside synthetic local acceptance.
