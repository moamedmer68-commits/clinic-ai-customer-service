# Feature Specification: Govern support cases

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** OPS-02 · P1 · programme phase 8. Acknowledge a complaint without assistant availability.

Handle handoff, operational notices, case ownership, staff activity and minimum platform governance before any pilot.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The staffed inbox receives the case (Priority P1)

**Primary outcome** · One durable reference, responsible owner and due time appear without claiming contact.

**Why this priority** · Acknowledge a complaint without assistant availability.

**Independent Test** Start with a patient reporting a failed booking while chat is unavailable. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given a patient reporting a failed booking while chat is unavailable, when the staffed inbox receives the case, then one durable reference, responsible owner and due time appear without claiming contact.

### User Story 2 - They reassign it and add a private note (Priority P1)

**Recovery and competing actions** · The new owner sees the history and the patient sees only addressed replies.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a shift manager with an overdue case. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a shift manager with an overdue case, when they reassign it and add a private note, then the new owner sees the history and the patient sees only addressed replies.

### User Story 3 - The ticket closes or their assignment changes (Priority P2)

**Authority and failure boundary** · The next view is masked and the former grant cannot reopen details.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with a support operator with a temporary grant. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given a support operator with a temporary grant, when the ticket closes or their assignment changes, then the next view is masked and the former grant cannot reopen details.

### Edge Cases

- A support operator with a temporary grant. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that one durable reference, responsible owner and due time appear without claiming contact (story 1).
- **FR-002** Ensure that the new owner sees the history and the patient sees only addressed replies (story 2).
- **FR-003** Ensure that the next view is masked and the former grant cannot reopen details (story 3).
- **FR-004** Provide branch handoffs, complaints, staff activity, operational alerts and minimum platform oversight.
- **FR-005** Distinguish saved, acknowledged, resolved and failed delivery.
- **FR-006** Escalate overdue work to a named shift manager and display approved contacts and staffed hours.
- **FR-007** Require independent approval for restricted support.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A case owns an ordered exchange and deadline. An assignment identifies the responder. A temporary grant limits fields, actions and duration.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Assigned owner and due time on every case, no false contact statement, revocation effective immediately.
- **SC-002** Every one of 20 cases has a deadline and owner, zero duplicated tickets or leaked internal notes and no contact claim without evidence.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 003, 004, 005, 006, 009. Staffing and public contacts require D05. Minimum admin controls ship before pilot. 020 extends oversight and 014 supplies optional assistant referrals.

[risk register](../../docs/master/RISK_REGISTER.md) · D02, D04, D05 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
