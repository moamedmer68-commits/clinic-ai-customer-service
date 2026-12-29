# Feature 009 session handoff

**2026-12-29** · `feature/009-reserve-and-move-visits` · base `main` @ `a12de51`

## Status summary

- **Tasks:** **19 of 20 complete** (`T001`–`T019`). **`T020` (`SC-003` — two independent authorised human bilingual reviewers, including native Egyptian Arabic review and Scenario 3 stale-choice verification) remains OPEN** until real human sign-offs are recorded in [review.md](review.md).
- **Entry authorization:** Provisional local isolated development recorded in [entry.md](entry.md) under CareDesk Constitution 0.3.0. Production `D03`/`D04`/`D05` policy sign-offs, downstream Feature 010/012/016 integrations, and rollout approvals remain separate open gates.
- **Default-off boundary:** Backend routes mount only when `BOOKING_AUTHORITY_ENABLED=true`. Frontend lazy bundle (`Booking-*.js`, `Booking-*.css`) mounts only when `VITE_BOOKING_AUTHORITY_ENABLED=1` and is completely excluded from the default-off production build.

## Delivered artefacts

- **Database migration (`007_reserve_and_move_visits`):** `migrations/versions/007_reserve_and_move_visits.{py,sql}` and `migrations/versions/007_reserve_and_move_visits_downgrade.sql` (`down_revision = "006_publish_doctor_inventory"`). Adds 5 forced-RLS tables (`clinic_patients`, `appointments`, `appointment_history`, `idempotency_keys`, `outbox_events`), global doctor GiST exclusion `ex_appointments_doctor_busy` (shared across clinics), unique blocking slot index, append-only `appointment_history` triggers, clinic permissions `booking.manage` and `clinic_patient.register`, 10 restricted security-definer booking functions, shared doctor advisory lock namespace `805`, live `appointments` subtraction in `schedule_public_slots` and `schedule_live_next_times`, and guarded non-empty downgrade refusal.
- **Backend service & routes:** `clinic_platform/booking/{__init__.py,service.py,routes.py}` wired default-off in `main.py` with `BookingAccessFilter` log redaction, single-source directory eligibility via `directory_public_preview`, and test-only `fault_injector` / `allow_foreign_cleanup` seams.
- **Bilingual UI (B02–B06):** `frontend/src/features/booking/{Booking.tsx,ReviewVisit.tsx,Receipt.tsx,VisitDetail.tsx,MoveVisit.tsx,CancelVisit.tsx,api.ts,messages.ts,booking.css}` styled with CareDesk `.cd-shell` tokens, Cairo time / EGP formatters, accessible inline validation, native `<dialog>` confirmation, and lazy mounting in `frontend/src/App.tsx` (matched before Feature 008 `/^\/book\/[^/]+$/` so `/book/review` and `/book/:offering` stay cleanly separated) and `frontend/vite.config.ts`.
- **Verification & CI:** `tests/reserve_and_move_visits/{conftest.py,test_migrations.py,test_booking_and_replay.py,test_atomic_move.py,test_holds_and_cancellations.py,test_performance.py}`, `frontend/playwright.booking.config.ts`, `frontend/booking-tests/booking-authority.spec.ts`, `.github/workflows/ci.yml` (10 Python/PG matrix suites + 8 disjoint Playwright suites), `docs/CI_CD.md`, and Spec Kit docs (`entry.md`, `tasks.md`, `contracts/booking-authority.openapi.yml`, `evidence.md`, `review.md`).

## Verified evidence snapshot

- **Backend (10 disjoint suites):** **348 passed, 0 failed, 0 skipped** — including Feature 009 (`12/12`, 100-claim race = 1 winner, 100 mid-move fault injections = 0 lost originals, AI-offline `p95 = 12.73 ms <= 750 ms`, `p99 = 31.33 ms <= 1500 ms`), Features 001–008 PostgreSQL regressions (`134/134`), and non-PG baseline (`202/202`).
- **Frontend & Browser:** `npm run typecheck` (`0` errors), default-off build (`0` `Booking-*` chunks), enabled build (`Booking-CGSeuOTy.js` 13.43 kB gzip), 8-suite disjoint Playwright discovery (`{ ui: 4, shell: 11, perf: 1, workplace: 1, directory: 1, discovery: 3, schedule: 1, booking: 1 }`), Feature 009 Playwright (`3/3` on Edge and `3/3` on Chromium 1254, 0 `axe-core` WCAG 2.2 AA violations, visually inspected 320 px RTL / 768 px dialog / 1280 px move screenshots), Feature 008 Scheduling regression (`3/3`), and Feature 005 Shell regression (`49/49`).

## Local rollback procedure

1. Unset `BOOKING_AUTHORITY_ENABLED` on the API process and rebuild frontend without `VITE_BOOKING_AUTHORITY_ENABLED=1` (verified: routes return `404` and `Booking-*` chunks are omitted).
2. Preserve all committed appointments, history, idempotency receipts, audit logs and outbox rows. Guarded `alembic downgrade 006_publish_doctor_inventory` is verified on empty disposable synthetic databases and refuses downgrade when booking rows exist.

## Next step

- `main` has **not** been modified automatically (per repository Git workflow).
- Feature 010 (`010-manage-patient-visits` — PAT-01 patient self-service review, dashboard, upcoming/past visits, profile, and support handoff fixtures) builds directly on top of Feature 009 (`007_reserve_and_move_visits` + booking authority APIs).
