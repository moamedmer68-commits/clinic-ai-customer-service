---
description: "Implementation tasks for CareDesk PAT-01 manage patient visits"
---

# Tasks: Manage patient visits

**Input**: [Specification](spec.md), [plan](plan.md), [research](research.md), [model](data-model.md), [ME/APT/HELP contract](contracts/interface.md), [OpenAPI](contracts/patient-visits.openapi.yml) and [validation guide](quickstart.md).

**Execution boundary**: Feature 010 stays strictly default-off (`PATIENT_PORTAL_ENABLED`, `VITE_PATIENT_PORTAL_ENABLED`). Use synthetic data on PostgreSQL 16 with the restricted runtime role. Family authority (`018`), payment checkout/refunds (`016`), reminders (`015`) and full clinic/staff support operations (`013`) remain outside this slice behind fixtures/boundaries.

## Phase 1: Setup

- [X] T001 Record local stacked base `1840df8` (off `feature/009-reserve-and-move-visits`; `main` untouched at `a12de51`), isolated development boundary, synthetic fixtures and rollback procedure in `specs/010-manage-patient-visits/entry.md`.
- [X] T002 Reconcile ME, APT and HELP endpoints, opaque cursor pagination, error envelopes and 013 support fixture boundary against `specs/010-manage-patient-visits/contracts/interface.md` and document the reviewed contract in `specs/010-manage-patient-visits/contracts/patient-visits.openapi.yml`.

## Phase 2: Foundational

- [X] T003 Add reviewable additive forward and guarded downgrade Alembic migration in `migrations/versions/008_manage_patient_visits.py`, `migrations/versions/008_manage_patient_visits.sql` and `migrations/versions/008_manage_patient_visits_downgrade.sql` (linear off `007_reserve_and_move_visits`). Bind to `data-model.md` for `patients.user_id`, `patients.display_name`, `patients.birth_date`, `patients.status`, `patients.origin_clinic_id`, `users.display_name`, `users.email`, `users.phone`, `users.password_hash`, `users.locale`, `users.status`, `users.auth_version`, `users.verified_at`, `appointments.slot_id`, `appointments.doctor_id`, `appointments.patient_id`, `appointments.service_id`, `appointments.pricing_id`, `appointments.actor_id`, `appointments.starts_at`, `appointments.ends_at`, `appointments.busy_from`, `appointments.busy_until`, `appointments.tz`, `appointments.amount_minor`, `appointments.currency`, `appointments.policy_version`, `appointments.source`, `appointments.status`, `appointments.hold_expires_at`, `appointments.previous_id`, `appointments.price_version`, `appointments.quote_expires_at`, `appointment_history.appointment_id`, `appointment_history.sequence`, `appointment_history.from_status`, `appointment_history.to_status`, `appointment_history.actor_id`, `appointment_history.reason_code`, `appointment_history.request_id`, `idempotency_keys.actor_id`, `idempotency_keys.operation`, `idempotency_keys.key_digest`, `idempotency_keys.request_digest`, `idempotency_keys.resource_id`, `idempotency_keys.status_code`, `idempotency_keys.result`, `idempotency_keys.expires_at`, `support_tickets.branch_id`, `support_tickets.conversation_id`, `support_tickets.opened_by`, `support_tickets.assigned_to`, `support_tickets.kind`, `support_tickets.summary`, `support_tickets.status`, `support_tickets.due_at` and `support_tickets.closed_at`. Enforce forced RLS on `support_tickets` and append-only `ticket_replies`, verified self-only patient visit listing (`patients.user_id = actor AND status = 'active'`, excluding provisional links), audit/idempotency constraints and guarded non-empty downgrade refusal (FR-001..FR-007).
- [X] T004 Add PostgreSQL 16 migration, single-head (`008_manage_patient_visits`), forced-RLS, default-off route, log-redaction and guarded downgrade tests in `tests/manage_patient_visits/conftest.py` and `tests/manage_patient_visits/test_migrations.py` (FR-007).
- [X] T005 Wire default-off `PATIENT_PORTAL_ENABLED` routes and access-log redaction in `main.py`, and lazy `VITE_PATIENT_PORTAL_ENABLED=1` routing and proxy rules in `frontend/src/App.tsx` and `frontend/vite.config.ts` (FR-007).

## Phase 3: User Story 1 — Guest selects branch/type/time, registers or signs in and resumes review (P1)

**Goal**: A guest picks a public slot, signs in or registers across a validated same-origin return path without repeating details, and lands on B02 review bound to the authenticated subject with fresh live fee/policy terms, bilingual Cairo formatting, changed-fee announcement + focus recovery and printable receipt.

**Independent Test**: Start unauthenticated on B01, choose a slot, register/sign in via validated return path (confirming untrusted external redirect targets are rejected), verify B02 re-fetches live current fee/terms, switch locale and change fee before acceptance, verify old/new fee announcement and cleared checkbox, and confirm once into a printable B03 receipt.

- [X] T006 [P] [US1] Write PostgreSQL 16 integration tests for guest slot selection → patient registration/login → profile completion (`GET/PATCH /api/v1/me` + `If-Match`) → fresh terms booking and changed-fee rejection in `tests/manage_patient_visits/test_patient_visits.py` (FR-001, FR-004, FR-005, FR-007).
- [X] T007 [US1] Implement authenticated patient self-service portal service (scoped `list_my_appointments` with subject/filter-bound opaque cursor, verified self projection, upcoming/past derivation and `support_tickets` 013 fixture intake) in `clinic_platform/patient_portal/__init__.py` and `clinic_platform/patient_portal/service.py` (FR-001, FR-002, FR-004, FR-006, FR-007).
- [X] T008 [US1] Expose `GET /api/v1/me/appointments`, `GET/POST /api/v1/tickets`, `GET /api/v1/tickets/{ticket_id}`, `POST /api/v1/tickets/{ticket_id}/replies` and `POST /api/v1/tickets/{ticket_id}/close` with localized `ar-EG`/`en-EG` errors and `PatientPortalAccessFilter` log redaction in `clinic_platform/patient_portal/routes.py` (FR-001..FR-007).
- [X] T009 [US1] Build guest selection→auth return guard, B01 selection handoff, I01 bilingual patient sign-in/register, B02 live-rechecked review (with changed-fee old/new announcement, acceptance reset and focus restore) and printable B03 receipt in `frontend/src/features/patient-portal/PatientPortal.tsx`, `frontend/src/features/patient-portal/GuestSlotPicker.tsx`, `frontend/src/features/patient-portal/PatientAuth.tsx`, `frontend/src/features/patient-portal/PatientReview.tsx`, `frontend/src/features/patient-portal/api.ts`, `frontend/src/features/patient-portal/messages.ts`, `frontend/src/features/patient-portal/state.ts` and `frontend/src/features/patient-portal/portal.css` (FR-001, FR-005, FR-007).

## Phase 4: User Story 2 — Timeout recovery, upcoming/past visits, profile and AI-offline support (P1)

**Goal**: After a timeout on confirmation, reopening `/me` or `/me/visits` displays the committed reference once or keeps the unresolved action clearly pending with safe X30 lookup and direct P13 support; patients manage upcoming/past visits, profile (`P03`), keyboard-only move/cancel (`B04`–`B06`) and direct support tickets (`P13`) even when AI is offline.

**Independent Test**: Simulate a timeout after commit, reopen `/me` and `/me/visits`, verify either a single committed reference or an explicit pending state with lookup + support (no duplicate booking), filter upcoming/past visits, update `/me/profile` with `If-Match`, move/cancel with keyboard only and submit/reply/close a direct `/me/help` support ticket with AI disabled.

- [X] T010 [P] [US2] Write PostgreSQL 16 tests for `GET /api/v1/me/appointments` upcoming/past/clinic/status filtering, opaque cursor pagination, replay/timeout single-reference verification, provisional-link exclusion and direct P13 `support_tickets` lifecycle (create, idempotent replay/mismatch, reply, close, stale `412`, AI-offline T10) in `tests/manage_patient_visits/test_support_tickets.py` and `tests/manage_patient_visits/test_patient_visits.py` (FR-002, FR-004, FR-006, FR-007, SC-001).
- [X] T011 [US2] Build bilingual P01 Dashboard (`/me`), P02 Appointments (`/me/visits` with accessible Upcoming/Past tabs and clinic/status/date filters), P03 Onboarding & Profile (`/me/profile`) and P13 Customer Support (`/me/help` with distinct system acknowledgment vs human reply and safe draft preservation) in `frontend/src/features/patient-portal/Dashboard.tsx`, `frontend/src/features/patient-portal/VisitsList.tsx`, `frontend/src/features/patient-portal/Profile.tsx` and `frontend/src/features/patient-portal/SupportHelp.tsx` (FR-002, FR-004, FR-006, FR-007).

## Phase 5: User Story 3 — Account switch isolation and zero foreign history (P2)

**Goal**: Switching accounts during review or opening a previous patient's `/visits/{id}` link wipes prior subject state immediately, displays zero foreign history/drafts/pending operations and directs the new patient to select a visit again; backend denies cross-patient visits, cross-patient cursors, foreign ticket/appointment references and non-patient audiences.

**Independent Test**: Start review or open a visit as Patient A, switch session to Patient B and open Patient A's `/visits/{id}` link; verify backend returns `404` and UI clears all Patient A state, displays zero foreign records and prompts Patient B to select a visit again.

- [X] T012 [P] [US3] Write PostgreSQL 16 negative-authority and account-switch tests verifying cross-patient `/visits/{id}` (`404`), cross-patient cursor rejection (`422`), provisional walk-in exclusion from `/me/appointments`, foreign ticket/appointment reference refusal (`404`) and staff audience denial (`403`) in `tests/manage_patient_visits/test_patient_visits.py` and `tests/manage_patient_visits/test_support_tickets.py` (FR-003, FR-007, SC-002).
- [X] T013 [US3] Enforce strict subject-bound `sessionStorage` state, sign-out/`401`/`pageshow` cache clearing, and account-switch recovery guidance across `frontend/src/features/patient-portal/state.ts` and `frontend/src/features/patient-portal/PatientPortal.tsx` (FR-003, FR-007, SC-002).

## Phase 6: Cross-cutting validation, CI and evidence

- [X] T014 [P] Add isolated Playwright suite in `frontend/playwright.patient-portal.config.ts` and `frontend/patient-portal-tests/patient-visits.spec.ts` covering `ar-EG` RTL `320px` guest→auth→locale-switch→changed-fee→printable receipt (US1/T13), timeout→pending/reconciled `/me` & `/me/visits` + keyboard-only move/cancel + `/me/profile` + AI-offline `/me/help` (US2/T06/T10/T22), Scenario 3 account-switch foreign link isolation (US3), forced-colors, `200%` text scaling, `axe-core` WCAG 2.2 AA (0 violations) and visually inspected synthetic screenshots on Edge and Chromium 1254 (SC-001, SC-002).
- [X] T015 Update `.github/workflows/ci.yml` and `docs/CI_CD.md` for isolated `010` PostgreSQL 16 matrix execution, baseline ignore, Playwright patient-portal suite and 9-suite disjoint discovery (FR-007).
- [X] T016 Run full quickstart, 001–009 regressions, default-off/enabled builds and rollback verification; record exact evidence in `specs/010-manage-patient-visits/evidence.md`, `specs/010-manage-patient-visits/review.md` and `specs/010-manage-patient-visits/SESSION_HANDOFF.md` (SC-001, SC-002).
- [ ] T017 Obtain independent bilingual walkthroughs and signatures from two independent authorised human reviewers (including native `ar-EG` review, Scenario 3 account-switch verification and bilingual unaided usability study evidence for SC-002/SC-003) in `specs/010-manage-patient-visits/review.md`; leave open until actual human execution and sign-offs (SC-002, SC-003).

## Dependencies & Execution Order

- Setup (`T001`–`T002`) → Foundational (`T003`–`T005`) → US1 (`T006`–`T009`) → US2 (`T010`–`T011`) → US3 (`T012`–`T013`) → Validation/CI (`T014`–`T017`).
- **MVP scope:** Phase 1 + Phase 2 + User Story 1 (`T001`–`T009`) proves guest selection → auth → live-terms review → printable receipt before adding timeout reconciliation, visits/profile/support (`US2`) and account-switch boundary tests (`US3`).
