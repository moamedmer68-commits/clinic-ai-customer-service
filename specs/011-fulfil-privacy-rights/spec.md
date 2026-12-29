# Feature Specification: Fulfil privacy rights

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** PAT-02 · P0 · programme phase 7. Export and erase with a legal hold exception.

Allow privacy settings, consent withdrawal, export, correction and deletion with verified identity and documented holds.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - They download the prepared archive twice (Priority P1)

**Primary outcome** · The first use returns only their permitted data and the second fails.

**Why this priority** · Export and erase with a legal hold exception.

**Independent Test** Start with a verified patient requesting their records. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given a verified patient requesting their records, when they download the prepared archive twice, then the first use returns only their permitted data and the second fails.

### User Story 2 - They correct the contact without accepting other purposes (Priority P1)

**Recovery and competing actions** · The correction is attributable and later sends respect withdrawal.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a patient disputing a contact and withdrawing reminders. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a patient disputing a contact and withdrawing reminders, when they correct the contact without accepting other purposes, then the correction is attributable and later sends respect withdrawal.

### User Story 3 - A reviewer processes it and later restores a backup (Priority P2)

**Authority and failure boundary** · Care continues through staff, retained fields are explained and erased content stays inaccessible.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with an erasure request with an active visit and a partial hold. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given an erasure request with an active visit and a partial hold, when a reviewer processes it and later restores a backup, then care continues through staff, retained fields are explained and erased content stays inaccessible.

### Edge Cases

- An erasure request with an active visit and a partial hold. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that the first use returns only their permitted data and the second fails (story 1).
- **FR-002** Ensure that the correction is attributable and later sends respect withdrawal (story 2).
- **FR-003** Ensure that care continues through staff, retained fields are explained and erased content stays inaccessible (story 3).
- **FR-004** Separate required and optional purposes in both languages.
- **FR-005** Verify the requester and beneficiary, give a due date, visible progress, decision, partial result and appeal route.
- **FR-006** Exclude other people, internal notes and security evidence from exports.
- **FR-007** Require a review date for every hold.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A request concerns one verified subject and purpose. A hold covers specified obligations. A result expires independently of the request.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** No foreign or previously erased content returned, active care protected.
- **SC-002** Across two tenants and one restored backup, zero erased or foreign items reappear, no expired or second downloads work and every retained item has a recorded reason.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 002, 003, 005, 007, 009. D04 must set lawful purposes, retention, review authority and region before real processing. Keep legacy export and deletion rights available during transition.

[risk register](../../docs/master/RISK_REGISTER.md) · D02, D04, D05 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
