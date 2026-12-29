# Feature Specification: Meter subscriptions

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** FIN-02 · P2 · programme phase 11. Change plan without losing upcoming visits.

Offer subscription tiers, trials, transparent changes, per-branch and AI caps and a continuity path during failed renewal.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - They examine the quote before accepting (Priority P1)

**Primary outcome** · The effective date, price, allowances and next charge are shown with no automatic trial charge.

**Why this priority** · Change plan without losing upcoming visits.

**Independent Test** Start with an owner reviewing a trial and a paid upgrade. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given an owner reviewing a trial and a paid upgrade, when they examine the quote before accepting, then the effective date, price, allowances and next charge are shown with no automatic trial charge.

### User Story 2 - Both requests arrive together (Priority P1)

**Recovery and competing actions** · Only one additional unit is reserved and the other receives a clear limit notice.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with two operators consuming the last available allowance. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given two operators consuming the last available allowance, when both requests arrive together, then only one additional unit is reserved and the other receives a clear limit notice.

### User Story 3 - The grace period ends (Priority P2)

**Authority and failure boundary** · New growth stops while the patient retains access, change, cancellation and privacy rights.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with a failed renewal and an upcoming visit above a lower tier’s limit. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given a failed renewal and an upcoming visit above a lower tier’s limit, when the grace period ends, then new growth stops while the patient retains access, change, cancellation and privacy rights.

### Edge Cases

- A failed renewal and an upcoming visit above a lower tier’s limit. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that the effective date, price, allowances and next charge are shown with no automatic trial charge (story 1).
- **FR-002** Ensure that only one additional unit is reserved and the other receives a clear limit notice (story 2).
- **FR-003** Ensure that new growth stops while the patient retains access, change, cancellation and privacy rights (story 3).
- **FR-004** Offer versioned tiers, usage, opt-in renewal, downgrade preview, cancellation at term end and export.
- **FR-005** Count branches, distinct doctors, staff seats and approved assistant conversations.
- **FR-006** Show warnings before exhaustion.
- **FR-007** Keep security and existing care independent of payment.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A plan revision defines price and allowances. A subscription selects a period. Usage reserves then consumes or releases a unit. Renewal has one invoice.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** One period per renewal, zero automatic visit deletion or unapproved overage.
- **SC-002** For 100 repeated renewal events one period and charge survive, no cap is exceeded and all scheduled visits remain manageable through downgrade.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 012, 016, 024. Pilot remains a manually agreed no-charge arrangement. Rates, trial terms and merchant approval stay open under D07. Assistant usage can remain zero with AI disabled.

[risk register](../../docs/master/RISK_REGISTER.md) · D04, D07 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
