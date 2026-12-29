# Tasks: Deliver queue updates

Inputs are [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [contracts/interface.md](contracts/interface.md), [research.md](research.md) and [quickstart.md](quickstart.md).

## Setup and foundation

- [X] T001 Record the pinned dependency, synthetic scope, open approvals, and rollback in `specs/015-deliver-queue-updates/entry.md`.
- [X] T002 Add PostgreSQL fixture and clean and guarded rollback tests in `tests/deliver_queue_updates/conftest.py` and `tests/deliver_queue_updates/test_migrations.py`.
- [X] T003 Pin the Alembic parent and install default-off restricted role operations, forced policies, and attributable audit with `migrations/versions/013_deliver_queue_updates.py` and `migrations/versions/013_deliver_queue_updates.sql` (FR-008).

## US1 · Oldest eligible patient receives a released offer, P1

Independent test races two desks for one released slot and verifies one proposal to the oldest eligible recipient.

- [X] T004 [US1] Test matching, replays, wrong scope, expiry, decline, leave, and booking review without confirmation in `tests/deliver_queue_updates/test_waitlist.py` (FR-001, FR-005, FR-008, SC-001, SC-002).
- [X] T005 [US1] Implement scoped enrollment, expiry and matching in `migrations/versions/013_deliver_queue_updates.sql`. Enforce the exact `data-model.md` fields `waiting_lists.patient_id`, `waiting_lists.service_id`, `waiting_lists.earliest`, `waiting_lists.latest`, `waiting_lists.priority`, `waiting_lists.status`, `waiting_lists.offered_slot_id`, `waiting_lists.offer_until` and `waiting_lists.offered_at` (FR-001, FR-005, SC-001).
- [X] T006 [US1] Expose versioned waiting-list, matching and decision operations using the Feature 009 review flow from `clinic_platform/messaging/routes.py` and `clinic_platform/messaging/service.py` (FR-001, FR-005, FR-008).
- [X] T007 [US1] Provide enrollment, offer countdown, decline, leave, and explicit link to booking review in `frontend/src/features/queue/Waiting.tsx` (FR-001, FR-005).

## US2 · Private trackable current turn, P1

Independent test reconnects a checked-in patient and verifies a fresh self-only snapshot or stale guidance without peer names.

- [X] T008 [US2] Test ownership, revoked desk scope, opaque peer projection, and one number per arrival in `tests/deliver_queue_updates/test_live_queue.py` (FR-002, FR-006, FR-008, SC-002).
- [X] T009 [US2] Project Feature 012 queue data without a second writer from `migrations/versions/013_deliver_queue_updates.sql`. Preserve `data-model.md` constraints on `queue_entries.appointment_id`, `queue_entries.doctor_id`, `queue_entries.local_day`, `queue_entries.number`, `queue_entries.status`, `queue_entries.called_at`, `queue_entries.served_at` and `queue_entries.estimated_at` (FR-002, FR-006).
- [X] T010 [US2] Implement patient and staff snapshot routes and bilingual polling, status, and stale recovery in `clinic_platform/messaging/routes.py` and `frontend/src/features/queue/Live.tsx` (FR-002, FR-006, FR-008).

## US3 · Consent withdrawal stops repeated delivery, P2

Independent test covers uncertain acceptance, permission withdrawal, reconciliation and visible terminal state.

- [X] T011 [US3] Test simulated dispatch, uncertain acknowledgment, replay, quiet hours, opt-out, canceled-visit suppression, revoked staff and credential expiry in `tests/deliver_queue_updates/test_delivery.py` (FR-003, FR-004, FR-007, FR-008, SC-002).
- [X] T012 [US3] Implement preference, channel verification, inbox and read operations in `migrations/versions/013_deliver_queue_updates.sql`, following `data-model.md` fields `notification_preferences.user_id`, `notification_preferences.purpose`, `notification_preferences.channel`, `notification_preferences.enabled`, `notification_preferences.locale`, `notification_preferences.quiet_hours`, `notification_preferences.endpoint_ref` and `notification_preferences.verified_at`. Reuse Feature 011 for `consents.patient_id`, `consents.actor_id`, `consents.purpose`, `consents.policy_version`, `consents.decision`, `consents.effective_at` and `consents.proof_digest` (FR-003, FR-004, FR-008).
- [X] T013 [US3] Use Feature 013 notifications for simulated delivery and separate status from read receipts in `migrations/versions/013_deliver_queue_updates.sql`, enforcing `data-model.md` fields `notifications.user_id`, `notifications.clinic_patient_id`, `notifications.appointment_id`, `notifications.channel`, `notifications.template`, `notifications.read_at`, `notifications.dedupe_key`, `notifications.deliver_at`, `notifications.status`, `notifications.attempts` and `notifications.provider_ref` (FR-003, FR-004, FR-007).
- [X] T014 [US3] Consume versioned reference events and deduplicate simulated outcomes without exposing provider transport in `clinic_platform/messaging/worker.py` and `migrations/versions/013_deliver_queue_updates.sql`. Apply `data-model.md` constraints for `outbox_events.kind`, `outbox_events.aggregate_id`, `outbox_events.aggregate_version`, `outbox_events.event_key`, `outbox_events.payload`, `outbox_events.status`, `outbox_events.attempts`, `outbox_events.available_at`, `outbox_events.lease_until`, `outbox_events.lease_owner`, `outbox_events.schema_revision`, `outbox_events.request_id`, `inbox_events.source`, `inbox_events.event_key`, `inbox_events.digest`, `inbox_events.status`, `inbox_events.received_at`, `inbox_events.processed_at` and `inbox_events.schema_revision` (FR-003, FR-007, SC-002).
- [X] T015 [US3] Generate staff expiry notices from existing Feature 006 state in `migrations/versions/013_deliver_queue_updates.sql`, preserving `data-model.md` scopes for `verifications.doctor_id`, `verifications.file_id`, `verifications.reviewer_id`, `verifications.status`, `verifications.reason_code`, `verifications.submitted_at`, `verifications.decided_at` and `verifications.expires_at` (FR-007).
- [X] T016 [US3] Expose bilingual preference, inbox and branch-delivery status interactions in `clinic_platform/messaging/routes.py` and `frontend/src/features/queue/Notifications.tsx` (FR-003, FR-004, FR-007).

## Integration, verification and acceptance

- [X] T017 Mount default-off routes and screen hooks in `main.py`, `frontend/src/App.tsx`, and `frontend/vite.config.ts` (FR-008).
- [X] T018 Run browser tests in `frontend/queue-tests/queue.spec.ts` with `frontend/playwright.queue.config.ts`. Retain synthetic RTL/LTR screenshots and record target-engine regression, migration, rollback and failure evidence in `specs/015-deliver-queue-updates/evidence.md` (FR-001–FR-008, SC-001, SC-002).
- [X] T019 Record review requirements, provisional decisions and the actual handoff in `specs/015-deliver-queue-updates/review.md` and `specs/015-deliver-queue-updates/SESSION_HANDOFF.md`.
- [ ] T020 Obtain independent human acceptance, native Egyptian Arabic review, release decisions and external channel approvals recorded in `specs/015-deliver-queue-updates/review.md` (SC-003).

## Dependencies and implementation strategy

Foundation precedes all three stories. Build and verify waitlist matching first, then the private-turn projection, then simulated notices. After foundation, each story's isolated fixture and screen tests can be authored independently, using a different source file. For example, the US1 matching race and the US2 revoked-viewer test require different fixtures and neither requires the other's outcome. Shared SQL and routing files are edited in sequence. Complete automated verification before human review, and keep the feature default-off throughout local work.
