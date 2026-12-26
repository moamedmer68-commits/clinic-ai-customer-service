# Feature Specification: Reconcile clinic payments

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** FIN-01 · P2 · programme phase 11. Reconcile one capture, failure and partial refund.

Collect at hosted checkout, support deposits, refunds, receipts, expenses, history and daily settlement.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - They return from hosted deposit checkout (Priority P1)

**Primary outcome** · A pending result stays pending until verified payment and booking evidence agree.

**Why this priority** · Reconcile one capture, failure and partial refund.

**Independent Test** Start with a patient with an accepted quote and a valid hold. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given a patient with an accepted quote and a valid hold, when they return from hosted deposit checkout, then a pending result stays pending until verified payment and booking evidence agree.

### User Story 2 - The finance team reconciles the day (Priority P1)

**Recovery and competing actions** · One charge is recorded for review and the lost time is never reclaimed.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a capture arriving twice after expiry. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a capture arriving twice after expiry, when the finance team reconciles the day, then one charge is recorded for review and the lost time is never reclaimed.

### User Story 3 - A second authorised person reviews the balance (Priority P2)

**Authority and failure boundary** · The excess is refused and the original receipt remains traceable.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with a partial refund followed by a larger request. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given a partial refund followed by a larger request, when a second authorised person reviews the balance, then the excess is refused and the original receipt remains traceable.

### Edge Cases

- A partial refund followed by a larger request. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that a pending result stays pending until verified payment and booking evidence agree (story 1).
- **FR-002** Ensure that one charge is recorded for review and the lost time is never reclaimed (story 2).
- **FR-003** Ensure that the excess is refused and the original receipt remains traceable (story 3).
- **FR-004** Show deposit, remaining amount, cancellation and refund terms before payment.
- **FR-005** Provide receipts, payment history, expenses, shift close and redacted settlement exceptions.
- **FR-006** Record failed attempts and assign uncertain or late captures to a staffed queue.
- **FR-007** Never collect card details in the application.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

An invoice has one source. A checkout freezes terms. A payment records capture. Each refund has a reason, remaining balance and independent decision. Expenses affect the relevant drawer.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** No duplicate credit, unexplained variance or unreviewed late capture.
- **SC-002** For 100 duplicated and reordered payment events, zero duplicate credits or over-refunds and zero unexplained minor units at daily settlement.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 009, 010, 011, 012, 013, 024. 012 owns cash and 009 owns capacity. 019 consumes payment verification for subscriptions. Merchant, accounting, tax and refund terms are unsigned D07 decisions.

[risk register](../../docs/master/RISK_REGISTER.md) · D03, D04, D05, D07 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
