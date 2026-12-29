# Tasks: Publish doctor inventory

**Input** `specs/008-publish-doctor-inventory/` · APT-01 · default-off local development

**Prerequisites** [Specification](spec.md), [plan](plan.md), [research](research.md), [data model](data-model.md), [SCH contract](contracts/interface.md), [quickstart](quickstart.md), [constitution](../../.specify/memory/constitution.md).

**Tests** Write each story's tests first. Use independent synthetic fixtures and PostgreSQL 16 with the restricted runtime role for persistence and concurrency. Keep runtime suites separate from the legacy baseline. Use fixture ports for downstream dependencies. 009 owns reservations and 013 owns integrated support cases.

**Format** `[P]` marks independent work on different files. `[USn]` identifies a user story. Each story has an independent validation checkpoint.

## Phase 1 · Setup

- [X] T001 Verify the Windows PowerShell 5.1 worktree and revision, run Spec Kit setup with `SPECIFY_FEATURE_NO_PERSIST=1`, and record the development scope in `specs/008-publish-doctor-inventory/SESSION_HANDOFF.md`.
- [X] T002 [P] Prepare Feature 005 component mappings and bilingual scheduling states in `specs/008-publish-doctor-inventory/SESSION_HANDOFF.md`. Use `ui-ux-pro-max` for focused form, feedback and RTL research, `frontend-design` for hierarchy critique, `design-taste-frontend` for responsive density, and `web-design-guidelines` to review the candidate primitives before integration. Retain CareDesk tokens and typography from `frontend/src/ui/tokens.css` and `frontend/src/ui/typography.css`.
- [X] T003 Record the owner-signed timezone, duration, closure and fee policies and the applicable D03/D05 decisions, predecessor or signed dependency contract, data classification, synthetic fixtures, accountable reviewer and rollback owner in `specs/008-publish-doctor-inventory/SESSION_HANDOFF.md`. Apply the entry rule in `docs/master/IMPLEMENTATION_ROADMAP.md`. All runtime work below depends on this evidence.

## Phase 2 · Foundation

- [X] T004 Reconcile the bounded SCH interface and permission matrix against `main.py`, `toolkit/appointment_store.py` and `toolkit/toolkits.py`. In `specs/008-publish-doctor-inventory/contracts/interface.md`, freeze request/response shapes for versioned hours, exception preview/commit, scoped impact, explicit reopening and public slots. Resolve how staff recover the closure result after an interrupted request, including stable idempotency and safe lookup, before persistence or UI integration. Document how fixture ports simulate 009 commitments and 013 cases without an additional appointment writer (FR-003, FR-007, FR-008).
- [X] T005 Add the restricted PostgreSQL 16 fixture, synthetic assignments in two clinics, same-name distinct identities, denied actor, isolated migration setup and replay barriers in `tests/publish_doctor_inventory/conftest.py`.
- [X] T006 Add reviewable additive forward and guarded downgrade migrations for the SCH-owned tables in `migrations/versions/005_publish_doctor_inventory.py`, `migrations/versions/005_publish_doctor_inventory.sql` and `migrations/versions/005_publish_doctor_inventory_downgrade.sql`. Cite `data-model.md` definitions for `working_hours.doctor_branch_id`, `working_hours.weekday`, `working_hours.opens`, `working_hours.closes`, `working_hours.valid_from`, `working_hours.valid_until`, `schedule_exceptions.doctor_branch_id`, `schedule_exceptions.starts_at`, `schedule_exceptions.ends_at`, `schedule_exceptions.kind`, `schedule_exceptions.reason_code`, `schedule_exceptions.created_by`, `appointment_slots.doctor_id`, `appointment_slots.doctor_branch_id`, `appointment_slots.service_id`, `appointment_slots.starts_at`, `appointment_slots.ends_at`, `appointment_slots.busy_from`, `appointment_slots.busy_until`, `appointment_slots.tz`, `appointment_slots.status`, and `appointment_slots.schedule_revision`. Enforce scoped composite keys, forced RLS, immutable offers, the cross-branch exclusion, and one open service/start revision. Apply migrations only to approved disposable synthetic targets (FR-001, FR-008).
- [X] T007 Add default-off backend and lazy frontend mounts in `main.py` and `frontend/src/App.tsx`. Reuse Feature 003 identity, session and CSRF, Feature 004 grant checks and Feature 006 eligibility, X32 switch and authoritative EGP terms. Scope each action and retry, keep private responses uncached and preserve minimal fail-closed audits (FR-008).

## Phase 3 · US1 · Withhold cross-practice overlaps (P1)

**Goal** Publish reviewed hours and offers without leaking foreign practice identity.

**Independent test** Using a shared doctor, race intersecting buffered offers between two practices and check that conflicts withhold inventory while preserving non-conflicting slots.

- [X] T008 [US1] Add red PostgreSQL race, query and contract tests in `tests/publish_doctor_inventory/test_publication.py`. Cover conflicting and adjacent busy intervals, stale and replayed commands, withdrawn grants and slots, blocking fixture commitments on withdrawn slots, X32/licence lapse, 60 local dates, and public paging capped at 31 dates (FR-001, FR-005, FR-006, FR-008; SC-001, SC-002; T02).
- [X] T009 [US1] Expand dated weekly rules in `clinic_platform/scheduling/rules.py` using Africa/Cairo civil dates, overnight splits, breaks, durations and travel buffers. Withhold unresolved dates and revalidate the advancing 60-day horizon. Use `data-model.md` definitions for `doctor_branches.doctor_id`, `doctor_branches.membership_id`, `doctor_branches.active_from`, `doctor_branches.active_until`, `doctor_branches.status`, `services.doctor_branch_id`, `services.consultation_type_id`, `services.labels`, `services.minutes`, `services.buffer_before`, `services.buffer_after` and `services.active` (FR-001, FR-005, FR-006).
- [X] T010 [US1] Implement the global doctor publication lock and atomic withdrawal/replacement in `clinic_platform/scheduling/service.py`. Use the fixed boolean occupancy operation against the fixture port and recheck authority, directory eligibility and horizon under lock. Resolve authoritative quotes from `data-model.md` definitions for `pricing.service_id`, `pricing.amount_minor`, `pricing.currency`, `pricing.valid_from` and `pricing.valid_until` through Feature 006 (FR-001, FR-005, FR-006, FR-008; SC-001).
- [X] T011 [US1] Implement GET/PUT B/hours and GET B/slots in `clinic_platform/scheduling/routes.py`. Derive scope and enforce documented statuses, revision preconditions, idempotency, bilingual errors, allowlisted currently eligible slots and opaque conflict handling (FR-001, FR-006, FR-008).
- [X] T012 [US1] Build the bounded D03 schedule calendar and B01 advisory slot-selection views in `frontend/src/features/scheduling/Calendar.tsx` and `frontend/src/features/scheduling/SlotSelection.tsx`. Reuse Feature 005 `Shell`, `LocaleProvider` and feedback primitives. Adapt the keyboard and visual patterns of `TimeChoice`, `VisitSummary` and `WorkList` to current server values without loading gallery fixtures. Provide a linear agenda, exact date, zone, fee, branch, updated availability and safe retry (FR-001, FR-005, FR-006, FR-008).

## Phase 4 · US2 · Preview exceptions and disambiguate civil times (P1)

**Goal** A scheduler can preview controlled exceptions without silently resolving a DST fold or gap.

**Independent test** With fresh synthetic rules, preview a holiday, missing local hour and repeated local hour. Require an explicit valid offset for the fold.

- [X] T013 [US2] Add red contract and domain tests in `tests/publish_doctor_inventory/test_exceptions.py` for precedence, overnight splitting, DST round-trips, branch-wide exceptions, permissions, affected counts, changed prices, conflict-safe retry and stale preview (FR-002, FR-004, FR-005, FR-008; T13).
- [X] T014 [US2] Implement DST gap/fold validation and the priority order emergency closure, ordinary closure, extra hours, weekly hours in `clinic_platform/scheduling/rules.py`. Preview own impact and opaque conflicts in `clinic_platform/scheduling/service.py`, and revalidate preview and actor before saving POST B/exceptions/preview and POST B/exceptions in `clinic_platform/scheduling/routes.py` (FR-002, FR-004, FR-005, FR-008).
- [X] T015 [US2] Implement D04 recurrence and exception forms in `frontend/src/features/scheduling/WorkingHours.tsx`. Use Feature 005 input, status and dialog primitives. Show locale-formatted local dates, absolute time and offset choices, field-level errors and updated impact. Retain safe draft fields without replaying mutations when language or authority changes (FR-002, FR-004, FR-005, FR-008).

## Phase 5 · US3 · Withdraw offers and assign closure impact (P2)

**Goal** During a closure, block new offers and produce accountable work for authorized staff.

**Independent test** Use synthetic held, confirmed, checked-in and in-service fixtures, close a branch while reading offers, reconcile each affected visit, and explicitly reopen validated future inventory.

- [X] T016 [US3] Add red closure and recovery tests in `tests/publish_doctor_inventory/test_closures.py`. Cover changed affected counts, authorization withdrawal during the lock, deduplicated closure/outreach work, all blocking states, other practice privacy, notification/model outage, unknown response, and explicit future-only reopening (FR-003, FR-004, FR-007, FR-008; SC-001, SC-002; T08).
- [X] T017 [US3] Implement restricted impact adapters in `clinic_platform/scheduling/continuity.py`. Bind the future reservation fixture port to `data-model.md` definitions for `appointments.slot_id`, `appointments.doctor_id`, `appointments.patient_id`, `appointments.service_id`, `appointments.pricing_id`, `appointments.actor_id`, `appointments.starts_at`, `appointments.ends_at`, `appointments.busy_from`, `appointments.busy_until`, `appointments.tz`, `appointments.amount_minor`, `appointments.currency`, `appointments.policy_version`, `appointments.source`, `appointments.status`, `appointments.hold_expires_at`, `appointments.previous_id`, `appointments.price_version` and `appointments.quote_expires_at`; validate scoped references in fixtures and redact patient data in SCH. Bind the committed-work adapter to `data-model.md` definitions for `outbox_events.kind`, `outbox_events.aggregate_id`, `outbox_events.aggregate_version`, `outbox_events.event_key`, `outbox_events.payload`, `outbox_events.status`, `outbox_events.attempts`, `outbox_events.available_at`, `outbox_events.lease_until`, `outbox_events.lease_owner`, `outbox_events.schema_revision` and `outbox_events.request_id`. Keep live downstream integration pending (FR-003, FR-007, FR-008).
- [X] T018 [US3] Commit closure, withdraw offers immediately under the applicable doctor locks, reconcile changed impact, record responsible authorized staff, minimal audit and durable deduplicated follow-up, and explicitly reopen future dates in `clinic_platform/scheduling/service.py` and `clinic_platform/scheduling/routes.py`. Preserve started care, require supervised changes to existing visits, and keep the adjacent practice isolated (FR-003, FR-004, FR-007, FR-008; SC-001, SC-002).
- [X] T019 [US3] Implement D05 closure confirmation, changed-count recovery and staff resolution list in `frontend/src/features/scheduling/Closures.tsx`. Use Feature 005 `Dialog` and feedback states, and the `WorkList` table/compact-list pattern with closure statuses and current values. Show distinct closure, case and notification results with safe read-back and authority-loss recovery (FR-003, FR-007, FR-008).

## Phase 6 · Polish and validation

- [X] T020 [P] Add and run the real Chromium and Edge RTL/LTR scheduling journeys with redacted synthetic screenshots in `frontend/scheduling-tests/publish-doctor-inventory.spec.ts` and `frontend/playwright.scheduling.config.ts`. Verify keyboard/focus, touch, 200% text, 400% zoom at 1280px, 320px reflow, large names, reduced motion, forced colors, contrast and automated WCAG 2.2 AA at narrow, intermediate and wide widths. Apply `web-design-guidelines` to changed UI and record fixes and retests (SC-002).
- [X] T021 [P] Measure p95 slot-view duration on two practices across 60 local dates in `tests/publish_doctor_inventory/test_performance.py`. Confirm 95% complete within 350 ms and reconcile zero overlap and ownership of all synthetic closure cases with the recorded target and traffic tier (SC-001, SC-002).
- [X] T022 Verify the [quickstart](quickstart.md), affected 001/003/004/005/006 regressions, separated suites, default-off route and build checks, and rollback on disposable synthetic PostgreSQL 16. Record commands, revision, failures, skips, screenshots and reconciliation in `specs/008-publish-doctor-inventory/SESSION_HANDOFF.md` (FR-008; SC-001, SC-002).
- [ ] T023 Prepare and record the bilingual walkthrough by two independent authorized human reviewers, including native Egyptian Arabic review and the safe response to scenario 3, in `specs/008-publish-doctor-inventory/SESSION_HANDOFF.md`. Leave open until actual sign-offs (SC-003).

## Dependencies and execution order

Setup → Foundation → US1 → US2 → US3 → Validation. T002 is design preparation and can run while entry evidence is assembled for T003. US2 and US3 extend the same rules and route files as US1, so land those changes in sequence. After story checkpoints, T020 and T021 can run concurrently in disjoint browser and backend suites. T022 consolidates the evidence. Independent human review remains T023.

## Parallel preparation examples

| Story | Separate work after its test contract is agreed |
| --- | --- |
| US1 | Backend publication work and review of the D03/B01 hierarchy on Feature 005 primitives |
| US2 | DST fixture design and design critique of the D04 offset and preview states |
| US3 | Restricted closure and continuity fixture design and D05 review of the changed-impact and focus return states |

## Implementation strategy

Deliver US1 as the smallest inventory proof behind default-off controls. Verify it independently before adding exceptions and closures. Use focused commits for source, tests and evidence. No 009 capability, push, merge or deployment is part of this work.
