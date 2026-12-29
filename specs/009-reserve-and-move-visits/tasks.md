---
description: "Implementation tasks for CareDesk APT-02 reserve, move and cancel visits"
---

# Tasks: Reserve, move and cancel visits

**Input**: [Specification](spec.md), [plan](plan.md), [research](research.md), [model](data-model.md), [APT/SCH contract](contracts/interface.md), [OpenAPI](contracts/booking-authority.openapi.yml) and [validation guide](quickstart.md).

**Execution boundary**: Feature 009 stays strictly default-off (`BOOKING_AUTHORITY_ENABLED`, `VITE_BOOKING_AUTHORITY_ENABLED`). Use synthetic data on PostgreSQL 16 with the restricted runtime role. Feature 010 owns extended patient review/history dashboards, 012 owns clinic attendance, and 016 owns online payment capture/refunds.

## Phase 1: Setup

- [X] T001 Record local base `a12de51`, isolated development boundary, provisional policies, synthetic fixtures and rollback procedure in `specs/009-reserve-and-move-visits/entry.md`.
- [X] T002 Reconcile APT/SCH endpoints, error envelopes, idempotency replay and X30 lookup against `specs/009-reserve-and-move-visits/contracts/interface.md` and document the reviewed contract in `specs/009-reserve-and-move-visits/contracts/booking-authority.openapi.yml`.

## Phase 2: Foundational

- [X] T003 Add reviewable additive forward and guarded downgrade Alembic migration in `migrations/versions/007_reserve_and_move_visits.py`, `migrations/versions/007_reserve_and_move_visits.sql` and `migrations/versions/007_reserve_and_move_visits_downgrade.sql` (linear off `006_publish_doctor_inventory`). Bind to `data-model.md` for `patients.user_id`, `patients.display_name`, `patients.birth_date`, `patients.status`, `patients.origin_clinic_id`, `clinic_patients.patient_id`, `clinic_patients.local_ref`, `clinic_patients.display_name`, `clinic_patients.phone`, `clinic_patients.status`, `clinic_patients.first_seen`, `appointment_slots.doctor_id`, `appointment_slots.doctor_branch_id`, `appointment_slots.service_id`, `appointment_slots.starts_at`, `appointment_slots.ends_at`, `appointment_slots.busy_from`, `appointment_slots.busy_until`, `appointment_slots.tz`, `appointment_slots.status`, `appointment_slots.schedule_revision`, `pricing.service_id`, `pricing.amount_minor`, `pricing.currency`, `pricing.valid_from`, `pricing.valid_until`, `appointments.slot_id`, `appointments.doctor_id`, `appointments.patient_id`, `appointments.service_id`, `appointments.pricing_id`, `appointments.actor_id`, `appointments.starts_at`, `appointments.ends_at`, `appointments.busy_from`, `appointments.busy_until`, `appointments.tz`, `appointments.amount_minor`, `appointments.currency`, `appointments.policy_version`, `appointments.source`, `appointments.status`, `appointments.hold_expires_at`, `appointments.previous_id`, `appointments.price_version`, `appointments.quote_expires_at`, `appointment_history.appointment_id`, `appointment_history.sequence`, `appointment_history.from_status`, `appointment_history.to_status`, `appointment_history.actor_id`, `appointment_history.reason_code`, `appointment_history.request_id`, `idempotency_keys.actor_id`, `idempotency_keys.operation`, `idempotency_keys.key_digest`, `idempotency_keys.request_digest`, `idempotency_keys.resource_id`, `idempotency_keys.status_code`, `idempotency_keys.result`, `idempotency_keys.expires_at`, `audit_logs.actor_id`, `audit_logs.branch_id`, `audit_logs.request_id`, `audit_logs.action`, `audit_logs.resource_type`, `audit_logs.resource_id`, `audit_logs.result`, `audit_logs.reason_code`, `outbox_events.kind`, `outbox_events.aggregate_id`, `outbox_events.aggregate_version`, `outbox_events.event_key`, `outbox_events.payload`, `outbox_events.status`, `outbox_events.attempts`, `outbox_events.available_at`, `outbox_events.lease_until`, `outbox_events.lease_owner`, `outbox_events.schema_revision` and `outbox_events.request_id`. Enforce forced RLS, unique blocking slot, global doctor GiST exclusion, append-only `appointment_history`, live SCH slot subtraction for blocking appointments and guarded non-empty downgrade refusal (FR-001..FR-008).
- [X] T004 Add PostgreSQL 16 migration, single-head, forced-RLS, default-off route and guarded downgrade tests in `tests/reserve_and_move_visits/conftest.py` and `tests/reserve_and_move_visits/test_migrations.py` (FR-008).
- [X] T005 Wire default-off `BOOKING_AUTHORITY_ENABLED` routes and access-log redaction in `main.py` and lazy `VITE_BOOKING_AUTHORITY_ENABLED=1` mount and proxy rules in `frontend/src/App.tsx` and `frontend/vite.config.ts` (FR-008).

## Phase 3: User Story 1 — Accept once, lose response, and retrieve without double booking (P1)

**Goal**: Direct, phone, walk-in and assisted bookings commit atomically under one authority; replaying the same idempotency key or running X30 lookup returns the exact committed receipt without creating a second booking, and 100 concurrent claims yield exactly one winner.

**Independent Test**: Seed an authenticated patient and clinic staff with published offerings; commit once, replay same key, replay mismatched key (`409`), call `POST /api/v1/operations/lookup` as caller and unrelated actor (`404`), and race 100 concurrent claims across patient and desk.

- [X] T006 [P] [US1] Write PostgreSQL 16 tests for direct online/phone/walk-in/assisted booking, provisional clinic-patient registration, replay idempotency, payload mismatch `409`, X30 lookup isolation, negative permissions and 100-claim concurrency race (T03, T06, X30) in `tests/reserve_and_move_visits/test_booking_and_replay.py` (FR-001, FR-004, FR-005, FR-008, SC-001, SC-002).
- [X] T007 [US1] Implement scoped booking transaction service, deterministic doctor/slot/appointment locking, direct booking, provisional clinic-patient creation, visit reads and X30 operation lookup in `clinic_platform/booking/__init__.py` and `clinic_platform/booking/service.py` (FR-001, FR-004, FR-005, FR-008, SC-001, SC-002).
- [X] T008 [US1] Expose `POST B/patients`, `POST B/appointments`, `GET B/appointments/{id}`, `GET /api/v1/visits/{id}` and `POST /api/v1/operations/lookup` with localized `ar-EG`/`en-EG` errors and access-log redaction in `clinic_platform/booking/routes.py` (FR-001, FR-004, FR-005, FR-008).
- [X] T009 [US1] Build bilingual B01/B02/B03/B04 review, receipt, lost-response lookup recovery and visit detail screens in `frontend/src/features/booking/Booking.tsx`, `frontend/src/features/booking/ReviewVisit.tsx`, `frontend/src/features/booking/Receipt.tsx`, `frontend/src/features/booking/VisitDetail.tsx`, `frontend/src/features/booking/api.ts`, `frontend/src/features/booking/messages.ts` and `frontend/src/features/booking/booking.css` (FR-001, FR-005, FR-008).

## Phase 4: User Story 2 — Atomic move preserves original on partial failure (P1)

**Goal**: Moving a confirmed visit locks original and target, enforces same clinic/branch/doctor/service and distinct slot, marks original `rescheduled` and inserts one `previous_id` successor atomically; any competing claim or injected mid-move fault leaves the original `confirmed` with unchanged price and history.

**Independent Test**: Seed a confirmed visit and competing target claim, then run 100 injected-fault failed moves and verify the original remains `confirmed` with unchanged price/version/history and zero orphan successors; then verify a clean atomic move links one successor.

- [X] T010 [P] [US2] Write PostgreSQL 16 tests for atomic move, identical-target rejection, cross-branch/service refusal, competing claim race, 100 mid-transaction fault-injected failed moves preserving original price/history (T07) and stale revision `412` in `tests/reserve_and_move_visits/test_atomic_move.py` (FR-002, FR-006, FR-008, SC-001, SC-002).
- [X] T011 [US2] Implement atomic reschedule/move with test-only mid-move fault-injection seam in `clinic_platform/booking/service.py` and `POST B/appointments/{id}/reschedule` in `clinic_platform/booking/routes.py` (FR-002, FR-006, FR-008, SC-001, SC-002).
- [X] T012 [US2] Build bilingual B05 move-visit comparison and conflict-recovery flow in `frontend/src/features/booking/MoveVisit.tsx` (FR-002, FR-006, FR-008).

## Phase 5: User Story 3 — Expired holds and changed terms reject stale choices (P2)

**Goal**: Optional 5-minute holds expire deterministically with history/outbox before capacity checks; confirming at/after expiry returns `410 expired` with fresh terms, revoking a grant under lock denies mutation, and cancelling or confirming with stale price/policy returns `409 conflict` with current terms for deliberate re-review.

**Independent Test**: Create a hold, test confirm before/at/after expiry (T05), revoke a staff grant before commit, bump clinic policy version or price before cancel/confirm, and verify no stale mutation takes effect and current terms are returned.

- [X] T013 [P] [US3] Write PostgreSQL 16 tests for 5-minute holds, confirm before/at/after expiry (T05), stale foreign hold cleanup / 503 failure boundary, grant revocation before commit, changed price/policy refusal with current terms, free unpaid cancellation with reason and replay-after-cancel current status in `tests/reserve_and_move_visits/test_holds_and_cancellations.py` (FR-003, FR-006, FR-007, FR-008, SC-001).
- [X] T014 [US3] Implement hold creation, expiry transition, hold confirmation and policy-checked cancellation in `clinic_platform/booking/service.py` and `POST B/holds`, `POST B/appointments/{id}/confirm` and `POST B/appointments/{id}/cancel` in `clinic_platform/booking/routes.py` (FR-003, FR-006, FR-007, FR-008).
- [X] T015 [US3] Build bilingual B06 cancellation and expired-hold/changed-terms re-review flow in `frontend/src/features/booking/CancelVisit.tsx` (FR-003, FR-006, FR-007, FR-008).

## Phase 6: Cross-cutting validation, CI and evidence

- [X] T016 [P] Write PostgreSQL 16 latency benchmark measuring p95 (target `<= 750 ms`) and p99 (`<= 1500 ms`) across booking/move/cancel commands and verifying AI-offline independence (T10) in `tests/reserve_and_move_visits/test_performance.py` (SC-001, SC-002).
- [X] T017 [P] Add isolated Playwright suite in `frontend/playwright.booking.config.ts` and `frontend/booking-tests/booking-authority.spec.ts` covering `ar-EG` RTL and `en-EG` LTR B02–B06 journeys, 320px/768px/1280px viewports, keyboard/focus, forced colors, `200%` text, `axe-core` WCAG 2.2 AA (0 violations) and synthetic screenshots on Edge and Chromium 1254 (SC-002).
- [X] T018 Update `.github/workflows/ci.yml` and `docs/CI_CD.md` for isolated `009` PostgreSQL 16 matrix execution, baseline ignore, Playwright booking suite and 8-suite disjoint discovery (FR-008).
- [X] T019 Run full quickstart, 001–008 regressions, default-off/enabled builds and rollback verification; record exact evidence in `specs/009-reserve-and-move-visits/evidence.md`, `specs/009-reserve-and-move-visits/review.md` and `specs/009-reserve-and-move-visits/SESSION_HANDOFF.md` (SC-001, SC-002).
- [ ] T020 Obtain independent bilingual walkthroughs and signatures from two independent authorized human reviewers (including native `ar-EG` review and Scenario 3 stale-choice verification) in `specs/009-reserve-and-move-visits/review.md`; leave open until actual sign-offs (SC-003).

## Dependencies & Execution Order

- Setup (`T001`–`T002`) → Foundational (`T003`–`T005`) → US1 (`T006`–`T009`) → US2 (`T010`–`T012`) → US3 (`T013`–`T015`) → Validation/CI (`T016`–`T020`).
- `T006`, `T010`, `T013`, `T016` and `T017` target separate test files and can run independently once their story foundations exist.
- **MVP scope:** Phase 1 + Phase 2 + User Story 1 (`T001`–`T009`) proves single-authority booking, idempotent replay, X30 lookup and 100-claim concurrency safety before adding atomic moves (`US2`) and holds/cancellations (`US3`).
