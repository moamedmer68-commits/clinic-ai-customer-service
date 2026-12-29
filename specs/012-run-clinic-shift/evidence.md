# Verification evidence · 012 · Run a clinic shift

**Branch** `feature/012-run-clinic-shift` · **Executed** 2026-12-29 · **Classification** Synthetic local verification only

## Environment and revision profile

| Field | Verified value |
| --- | --- |
| Base revision | `7fb13b0` (`chore/integrate-009-010` in isolated worktree `wt-012`; `main` untouched pending explicit merge approval) |
| Primary Alembic head | `010_run_clinic_shift` (dynamic single-head linearization: `down_revision = "009_fulfil_privacy_rights"` if `009_fulfil_privacy_rights.py` exists else `"008_manage_patient_visits"`, zero multiple heads now and upon future 011+012 integration) |
| OpenAPI contract | `3.1.0`, valid YAML, 12 versioned APT/Q/FIN paths composing 003/004 sessions & grants and 009 booking authority ([clinic-shift.openapi.yml](contracts/clinic-shift.openapi.yml)) |
| CI workflow | Valid YAML, 12 isolated Python/PG matrix suites (`baseline`, `001`, `002`, `003`, `004-grants`, `004-compat`, `006`, `007`, `008`, `009`, `010`, `012`) + 10 disjoint Playwright suites |
| Backend runtime | Python 3.12 (`caredesk-001-test-runner`), pytest, FastAPI, Pydantic, SQLAlchemy 2, psycopg 3, Alembic |
| Disposable PostgreSQL 16 target | `caredesk-003-pg` on internal Docker network `caredesk-003-tests` (zero published host ports) |
| Frontend runtime | Node.js, TypeScript, Vite 6.4.6, React 18, Playwright (Edge), axe-core WCAG 2.2 AA |
| Isolation controls | Per-test isolated schemas and non-owner `runtime_<hex32>` roles (`NOBYPASSRLS`), forced PostgreSQL 16 RLS on all 5 new tables (`queue_entries`, `invoices`, `payments`, `cash_expenses`, `reconciliations`), default-off flags `CLINIC_SHIFT_ENABLED` and `VITE_CLINIC_SHIFT_ENABLED` |

## Backend automated test suite results (PostgreSQL 16)

| Suite | Environment / profile | Passed | Failed | Skipped | Duration |
| --- | --- | ---: | ---: | ---: | ---: |
| `tests/run_clinic_shift` (Feature 012) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 9 | 0 | 0 | 24.63 s |
| `tests/reserve_and_move_visits` (Feature 009 regression) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 12 | 0 | 0 | included in 73.65 s combined run |
| `tests/manage_patient_visits` (Feature 010 regression) | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PG 16) | 8 | 0 | 0 | included in 73.65 s combined run |
| **Combined PG 16 verification run** | `tests/run_clinic_shift tests/reserve_and_move_visits tests/manage_patient_visits` | **29** | **0** | **0** | **73.65 s** |

- `python -m compileall -q clinic_platform migrations main.py tests/run_clinic_shift`: **Exit 0**
- YAML validation (`.github/workflows/ci.yml` — 12 suites; `specs/012-run-clinic-shift/contracts/clinic-shift.openapi.yml` — 12 paths): **Exit 0**
- Spec Kit discovery (`.specify/scripts/python/check_prerequisites.py --json --require-spec --require-tasks --include-tasks`): **Exit 0**

## Frontend build and Playwright verification results

| Check | Scope / configuration | Passed | Failed | Skipped | Notes |
| --- | --- | ---: | ---: | ---: | --- |
| `npm run typecheck` | `tsc --noEmit` | Pass | 0 | 0 | Zero TypeScript diagnostics |
| `npm run build` (default-off) | `VITE_CLINIC_SHIFT_ENABLED` unset | Pass | 0 | 0 | 1.91 s; `ClinicShift-*` excluded (`0` chunks); `index-qjpOlcYE.js` 59.52 kB gzip |
| `npm run build` (enabled) | `VITE_CLINIC_SHIFT_ENABLED=1` | Pass | 0 | 0 | 1.90 s; lazy `ClinicShift-C6dYi9lJ.js` 25.46 kB gzip, `ClinicShift-CIPyun9R.css` 4.72 kB gzip |
| Disjoint 10-suite discovery | Exact CI script (`ui=4, shell=11, perf=1, workplace=1, directory=1, discovery=3, schedule=1, booking=1, portal=1, shift=1`) | Pass | 0 | 0 | Pairwise disjoint across all 10 Playwright suites |
| `playwright.shift.config.ts` (Edge) | `frontend/shift-tests/clinic-shift.spec.ts` (`ar-EG` 320 px & 768 px, `en-EG` 1280 px) | 3 | 0 | 0 | 5.9 s; 0 WCAG 2.2 AA `axe-core` violations; forced-colors, `200%` text scaling & keyboard check-in passed |
| `playwright.patient-portal.config.ts` (Feature 010 regression, Edge) | `frontend/patient-portal-tests/patient-visits.spec.ts` | 3 | 0 | 0 | 5.3 s; confirms `App.tsx` preserved Feature 010 mount |

### Visually inspected synthetic screenshots (gitignored under `frontend/test-results/clinic-shift/`)

| Scenario | Locale & viewport | Ignored local path | Visual verification |
| --- | --- | --- | --- |
| US1 `R01` Reception desk keyboard check-in (`#1`) & shared-phone arrivals | `ar-EG` (RTL), `320×820` | `frontend/test-results/clinic-shift/clinic-shift-US1-ar-EG-RTL-80f86-4-pseudonymous-waiting-room/shift-r01-reception-ar-EG-320.png` | CareDesk `.cd-shell` RTL layout, Nile-green `#00635D` active badge & circular `#1`, Cairo time `Africa/Cairo`, zero horizontal overflow (`scrollWidth <= 320`) |
| US1 `R04` Pseudonymous public waiting room screen | `ar-EG` (RTL), `320×820` | `frontend/test-results/clinic-shift/clinic-shift-US1-ar-EG-RTL-80f86-4-pseudonymous-waiting-room/shift-r04-waiting-public-ar-EG-320.png` | Large `#1` marker + `تم النداء` badge + doctor name only; zero patient names or phone numbers rendered |
| US2 `D01` Doctor agenda with opaque other-clinic busy interval | `en-EG` (LTR), `1280×900` | `frontend/test-results/clinic-shift/clinic-shift-US2-en-EG-LTR-e1949-ls-R03-separation-of-duties/shift-d01-doctor-agenda-en-EG-1280.png` | Clean 224px left rail, Next patient card, tabular `Your assigned visits today` table, isolated `Other-clinic busy intervals (opaque)` aside showing only `06:00 PM – 06:30 PM` |
| US3 `F02` Printable cash receipt & bounded refund form | `ar-EG` (RTL), `768×900` | `frontend/test-results/clinic-shift/clinic-shift-US3-ar-EG-768-baca3--forced-colors-and-200-zoom/shift-f02-receipt-ar-EG-768.png` | Green `✓ تم التحصيل` badge, `<bdi dir="ltr">RCP-20261230AA</bdi>`, `٣٥٠٫٠٠ ج.م.`, `إعادة الطباعة لا تُنشئ أي قيد مالي جديد.` safety badge, zero clipping |
| US3 `F03` Daily close with `-500` minor-unit variance explanation | `ar-EG` (RTL), `768×900` | `frontend/test-results/clinic-shift/clinic-shift-US3-ar-EG-768-baca3--forced-colors-and-200-zoom/shift-f03-close-variance-ar-EG-768.png` | Four exact EGP KPI cards, red variance banner (`−٥٫٠٠ ج.م. (-500 قرش)`) with alert icon, mandatory explanation textarea with 3px blue focus ring, localized Arabic expense placeholders |
| US3 `F03` Locked read-only final close after independent approval | `en-EG` (LTR), `1280×900` | `frontend/test-results/clinic-shift/clinic-shift-US3-ar-EG-768-baca3--forced-colors-and-200-zoom/shift-f03-close-locked-en-EG-1280.png` | Green `Closed & locked` final report displaying `EGP 350.00` expected, `EGP 345.00` counted, `−EGP 5.00` variance, closer (`هالة نبيل`) and independent approver (`طارق شريف`) |

## Proof summary by requirement and scenario

| Verification area | Observed result |
| --- | --- |
| **Migration, coordination, forced RLS & guarded downgrade (`T003`–`T005`, `FR-008`)** | Single Alembic head `010_run_clinic_shift`, dynamic `down_revision` (`009_fulfil_privacy_rights` if present else `008_manage_patient_visits`), collision-free shared CHECK constraints preserving all 011 literals when `privacy_requests` exists, forced RLS on all 5 tables, runtime direct-read blocked (`DBAPIError`), clean `010 → 008 → 010` round-trip, non-empty downgrade refused with `RuntimeError`, default-off omits routes & `ClinicShift-*` bundle, `ClinicShiftAccessFilter` redacts IDs & query strings. |
| **US1 · Branch-scoped search, shared-phone non-merging, single atomic queue # (`FR-001`, `FR-004`, `SC-001`, `SC-002`)** | Call & walk-in sharing `+201005551234` stay strictly distinct; Branch A2 & Tenant B hidden; concurrent two-desk check-in race issues strictly 1 queue number; concurrent queue call-next advances 1 ticket; public queue view hides full identity; 10-arrival median check-in << 20 s; revoking desk grant denies the very next search & agenda read (`404`). |
| **US2 · Assigned-doctor clinical transitions & separation of duties (`FR-002`, `FR-005`, `FR-006`)** | Receptionist denied `403` on `in_service`/`completed` and `409` on `no_show` once checked in/in service/completed; unassigned doctor denied `404`; 15-minute grace window enforced; check-in vs no-show race resolves with 1 winner; exceptional pre-service cancel requires `reason_code`; doctor-only denied `403` on provisional patient creation; doctor agenda reveals other-clinic bookings solely as opaque busy intervals. |
| **US3 · Cash idempotency, read-only reprint, refunds & variance-approved close (`FR-003`, `FR-007`, `FR-008`)** | Cash capture replay returns identical single receipt (`replayed=True`, 1 payment row); key mismatch fails `409`; 3 receipt reprints create zero new payments; partial refund works and over-refund fails `409`; receptionist denied `403` on close; accountant denied `403` on clinical/patient reads; `35,000` vs `34,500` (`-500` variance) requires reason (`422` if blank), blocks self-approval (`403`), requires fresh MFA (`403` if stale), and locks immutable after independent approval (`409` on post-close cash); balanced close with expense locks with 0 unexplained minor units. |

## Explicit synthetic boundaries (not claimed certified)

1. **Shift supervisor status/cash policy entry sign-off, bilingual staff usability timing study (`SC-002` / `T22`), and two independent authorised human reviewers (`T019` / `SC-003`)** — protocol prepared in [review.md](review.md) and left explicitly **OPEN** until executed and signed by real human reviewers.
2. **Risk Register decisions (`D03`, `D04`, `D05`, `D07`), Feature 015 queue wait estimates & automated notifications, Feature 016 online payment settlement gateways, and production rollout authorization** — remain separately governed outside synthetic local acceptance.
