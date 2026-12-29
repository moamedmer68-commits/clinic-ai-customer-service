# Tasks: Reconcile clinic payments

**Input** · `specs/016-reconcile-clinic-payments/`
**Verification** · Separate synthetic PostgreSQL 16 fixtures for T11 and browser RTL/LTR tests.
**Boundaries** · 009 owns booking. 012 owns cash. Feature 024, accounting policy, merchant approvals and human acceptance remain open.

## Phase 1: Setup

- [X] T001 Record sandbox entry, exact dependency, fixture isolation, provisional terms and open decisions in `specs/016-reconcile-clinic-payments/entry.md`.

## Phase 2: Foundation

- [X] T002 Write single-head, upgrade, no-direct-access, rollback and default-off tests in `tests/reconcile_clinic_payments/test_migration.py`.
- [X] T003 Add sandbox tables and grant scoped functions in `migrations/versions/014_reconcile_clinic_payments.py` and `migrations/versions/014_reconcile_clinic_payments.sql`. Cite `data-model.md` fields `checkout_sessions.invoice_id`, `checkout_sessions.provider`, `checkout_sessions.reference`, `checkout_sessions.amount_minor`, `checkout_sessions.currency`, `checkout_sessions.expires_at`, `checkout_sessions.status`, `inbox_events.source`, `inbox_events.event_key`, `inbox_events.digest`, `inbox_events.status`, `inbox_events.received_at`, `inbox_events.processed_at`, `inbox_events.schema_revision`.
- [X] T004 Implement mandatory allow/deny audit, revoked sessions, trusted origin, redacted access logs and independent default-off API and frontend mounting in `clinic_platform/billing/routes.py`, `clinic_platform/billing/service.py`, `main.py`, `frontend/src/App.tsx` and `frontend/vite.config.ts` (FR-008). Cite `data-model.md` fields `audit_logs.actor_id`, `audit_logs.branch_id`, `audit_logs.request_id`, `audit_logs.action`, `audit_logs.resource_type`, `audit_logs.resource_id`, `audit_logs.result`, `audit_logs.reason_code`.

## Phase 3: US1 Hosted deposit (P1)

**Independent test** · Hold a real synthetic slot and verify pending browser status, verified capture, explicit return confirmation and one canonical booking receipt.

- [X] T005 [US1] Write quote, replay, verified capture, failed event and checkout ownership tests in `tests/reconcile_clinic_payments/test_journey.py` (FR-001, FR-004, FR-007, FR-008).
- [X] T006 [US1] Implement scope-bound quotes, frozen terms, explicit acceptance and the 009 confirmation command in `migrations/versions/014_reconcile_clinic_payments.sql` and `clinic_platform/billing/service.py`. Cite `data-model.md` fields `invoices.branch_id`, `invoices.appointment_id`, `invoices.subscription_id`, `invoices.number`, `invoices.amount_minor`, `invoices.currency`, `invoices.status`, `invoices.issued_at`, `invoices.due_at`.
- [X] T007 [US1] Implement local simulated provider, allowlisted signed callback and stable event receipt in `clinic_platform/billing/sandbox.py` and `migrations/versions/014_reconcile_clinic_payments.sql`. Cite `data-model.md` fields `payments.invoice_id`, `payments.checkout_id`, `payments.collected_by`, `payments.method`, `payments.provider`, `payments.reference`, `payments.amount_minor`, `payments.currency`, `payments.status`, `payments.captured_at`, `payments.receipt_no`.
- [X] T008 [US1] Build P14/P15 / sandbox checkout and link the existing hold flow in `frontend/src/features/finance/Finance.tsx` and `frontend/src/features/booking/ReviewVisit.tsx` (FR-001, FR-004, FR-005, FR-007). *(Note: linked into live patient review surface `frontend/src/features/patient-portal/PatientReview.tsx` and `PatientPortal.tsx`.)*

## Phase 4: US2 Daily reconciliation (P1)

**Independent test** · Expire a held slot before callback and replay 100 events including reversed delivery; retain one charge for review and do not reopen the slot.

- [X] T009 [US2] Write late/reordered/mismatched callback, settlement and synthetic statement tests in `tests/reconcile_clinic_payments/test_journey.py` (FR-002, FR-006, SC-001, SC-002).
- [X] T010 [US2] Build redacted exceptions and daily EGP settlement beside the existing cash drawer and expenses in `migrations/versions/014_reconcile_clinic_payments.sql` and `frontend/src/features/finance/Finance.tsx` (FR-005, FR-006). Cite `data-model.md` fields `expenses.category`, `expenses.actor_id`, `expenses.amount_minor`, `expenses.currency`, `expenses.spent_at`, `expenses.file_id`, `expenses.status`, `expenses.method`, `reconciliations.local_day`, `reconciliations.closed_by`, `reconciliations.expected_minor`, `reconciliations.actual_minor`, `reconciliations.currency`, `reconciliations.status`, `reconciliations.reason`. Reuse 012 expense and cash close commands and do not copy their journal.
- [X] T011 [US2] Connect 009 booking outbox continuity and document its inherited constraints in `specs/016-reconcile-clinic-payments/entry.md`. Cite `data-model.md` fields `outbox_events.kind`, `outbox_events.aggregate_id`, `outbox_events.aggregate_version`, `outbox_events.event_key`, `outbox_events.payload`, `outbox_events.status`, `outbox_events.attempts`, `outbox_events.available_at`, `outbox_events.lease_until`, `outbox_events.lease_owner`, `outbox_events.schema_revision`, `outbox_events.request_id`.

## Phase 5: US3 Independent refunds (P2)

**Independent test** · A second staff member with fresh step-up approves a partial refund. Reject the original actor and a competing excessive refund while retaining the original receipt.

- [X] T012 [US3] Write authority, balance race and receipt trace tests in `tests/reconcile_clinic_payments/test_refunds.py` (FR-003, FR-008, SC-001, SC-002).
- [X] T013 [US3] Implement refund reservations, independent approval, idempotent sandbox dispatch and receipt projection in `migrations/versions/014_reconcile_clinic_payments.sql` and `clinic_platform/billing/service.py`. Cite `data-model.md` fields `refunds.payment_id`, `refunds.requested_by`, `refunds.provider`, `refunds.reference`, `refunds.amount_minor`, `refunds.currency`, `refunds.reason_code`, `refunds.status`, `refunds.settled_at`, `refunds.invoice_adjustment_no`.
- [X] T014 [US3] Expose scoped F01/F02 online payment and refund controls plus original receipt and link existing cash collection in `frontend/src/features/finance/Finance.tsx` and `frontend/src/features/desk/ClinicShift.tsx`.

## Phase 6: Verification and acceptance

- [X] T015 Validate backend, disjoint Playwright suite, bilingual RTL/LTR keyboard and narrow layouts, screenshots, axe, and enabled and default-off builds in `frontend/finance-tests/sandbox-finance.spec.ts` and `frontend/playwright.finance.config.ts`.
- [X] T016 Record exact evidence, rollback, open provider and finance approvals, and follow-up integration dependency in `specs/016-reconcile-clinic-payments/SESSION_HANDOFF.md`.
- [ ] T017 Obtain two independent human approvals, native Egyptian Arabic review, staffed settlement rehearsal, accountant and provider decisions plus feature 024 gate in `specs/016-reconcile-clinic-payments/SESSION_HANDOFF.md` (SC-003).

## Dependencies and execution strategy

T001–T004 precede all stories. US2 reuses the US1 capture ledger. US3 reuses the common charge evidence and can build its tests in parallel with the settlement UI. Browser work can use the transport contract alongside backend integration tests once the scoped DTOs are stable. Deliver one synthetic checkout–booking path first, then late reconciliation and refund approval. Human gate T017 remains separately owned and does not block bounded local implementation.

## Resolved analysis findings

| Finding | Resolution |
| --- | --- |
| A01 Return redirect lacked an explicit independent confirmation step | T006 verifies the persisted capture and delegates confirmation to 009 using frozen terms and current authority. A GET performs status lookup only. |
| A02 Proposed journal terms might be mistaken for signed policy | [Local entry](entry.md) defines provisional sandbox EGP terms and keeps production requirements open. |
| A03 Feature 016 must preserve the 012 cash drawer and 009 booking outbox | T010 and T011 explicitly reuse their owning commands. |
| A04 T19 applies to Feature 019 subscription state | T015 covers the applicable payment verification fixture. Subscription lifecycle acceptance remains future work. |

Coverage review mapped FR-001–FR-008 and SC-001–SC-003 to T002–T017. SC-003 remains human-owned. No constitution exception was identified.
