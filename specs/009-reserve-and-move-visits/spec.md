# Feature Specification: Reserve, move and cancel visits

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** APT-02 · P0 · programme phase 6. Commit, replay, cancel and move through the same authority.

Use a single authority for direct, phone, walk-in and assisted book, cancel and atomic move with expiry, terms, history and idempotency.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - They accept once and lose the response (Priority P1)

**Primary outcome** · The same confirmed reference can be retrieved without a second booking.

**Why this priority** · Commit, replay, cancel and move through the same authority.

**Independent Test** Start with an authenticated patient reviewing a specific person, time and fee. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given an authenticated patient reviewing a specific person, time and fee, when they accept once and lose the response, then the same confirmed reference can be retrieved without a second booking.

### User Story 2 - A move fails partway (Priority P1)

**Recovery and competing actions** · The original remains confirmed with its original price and history.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a confirmed visit and a competing claim for the new time. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a confirmed visit and a competing claim for the new time, when a move fails partway, then the original remains confirmed with its original price and history.

### User Story 3 - The patient attempts confirmation or cancellation (Priority P2)

**Authority and failure boundary** · No stale choice takes effect and current terms are offered for fresh review.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with an expired hold or changed cancellation terms. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given an expired hold or changed cancellation terms, when the patient attempts confirmation or cancellation, then no stale choice takes effect and current terms are offered for fresh review.

### Edge Cases

- An expired hold or changed cancellation terms. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that the same confirmed reference can be retrieved without a second booking (story 1).
- **FR-002** Ensure that the original remains confirmed with its original price and history (story 2).
- **FR-003** Ensure that no stale choice takes effect and current terms are offered for fresh review (story 3).
- **FR-004** Use one rule for online, telephone, walk-in and assisted visits.
- **FR-005** Require explicit patient, branch, doctor, type, local time, price and policy agreement.
- **FR-006** Allow cancellation with a reason and atomic moves within the same branch, doctor and service in the pilot.
- **FR-007** Keep changes free for unpaid visits before start only if approved.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A visit binds beneficiary, actor and immutable price and time. A hold blocks briefly. A move links one successor. A receipt identifies the committed result.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Exactly one winner, no lost original, identical committed receipt for valid replay even without provider.
- **SC-002** Exactly one winner in 100 concurrent claims, no lost originals in 100 failed moves, one receipt per valid retry and 95% of commands within 750 ms.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 003, 004, 006, 008. 010 owns review screens, 012 attendance and 016 deposits. Cross-clinic rebooking requires independent actions. Held and pending payment never justify a success message.

[risk register](../../docs/master/RISK_REGISTER.md) · D03, D04, D05 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
