# Feature Specification: Run a clinic shift

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** OPS-01 · P1 · programme phase 8. Operate one branch shift including cash.

Run a doctor's day and a reception shift with scoped search, calls, walk-ins, attendance, cancellations, no-shows, waiting room, cash and close.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - They search within the branch and record the new arrival (Priority P1)

**Primary outcome** · The two people stay distinct and check-in issues one queue number.

**Why this priority** · Operate one branch shift including cash.

**Independent Test** Start with a receptionist handling a call and a walk-in with the same phone. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given a receptionist handling a call and a walk-in with the same phone, when they search within the branch and record the new arrival, then the two people stay distinct and check-in issues one queue number.

### User Story 2 - The doctor starts and finishes the visit (Priority P1)

**Recovery and competing actions** · The agenda updates and the receptionist cannot complete care or mark that patient absent.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a checked-in patient and an assigned doctor. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a checked-in patient and an assigned doctor, when the doctor starts and finishes the visit, then the agenda updates and the receptionist cannot complete care or mark that patient absent.

### User Story 3 - They inspect the drawer and request close (Priority P2)

**Authority and failure boundary** · One receipt exists and the difference needs a reason and independent approval.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with a collector repeating a cash submission and a closer finding a discrepancy. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given a collector repeating a cash submission and a closer finding a discrepancy, when they inspect the drawer and request close, then one receipt exists and the difference needs a reason and independent approval.

### Edge Cases

- A collector repeating a cash submission and a closer finding a discrepancy. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that the two people stay distinct and check-in issues one queue number (story 1).
- **FR-002** Ensure that the agenda updates and the receptionist cannot complete care or mark that patient absent (story 2).
- **FR-003** Ensure that one receipt exists and the difference needs a reason and independent approval (story 3).
- **FR-004** Offer a keyboard agenda, minimum patient directory, calls, walk-ins, moves, cancellations, check-in, waiting list and no-show review.
- **FR-005** Allow no-show only for an unchecked confirmed visit after the approved grace period.
- **FR-006** Keep the doctor’s agenda limited to assigned work.
- **FR-007** Show collector, total, reference and printable receipt.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A provisional patient has a local reference. A checked-in visit owns one daily number. An invoice records the charge and the drawer records counted cash.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** 10 synthetic arrivals, median check-in ≤20 s, no duplicate receipt and balanced drawer.
- **SC-002** For 10 arrivals median check-in is at most 20 seconds, duplicate collection yields one receipt and the close has zero unexplained minor units.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 003, 004, 005, 006, 009. Queue estimates and automated delivery belong to 015. Cash collection precedes online settlement in 016. A doctor role alone cannot create provisional patients.

[risk register](../../docs/master/RISK_REGISTER.md) · D03, D04, D05, D07 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
