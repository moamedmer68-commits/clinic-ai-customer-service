# Feature Specification: Manage patient visits

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** PAT-01 · P1 · programme phase 7. Complete and retrieve a visit in both languages.

Guest selects branch, type and time then signs in without repeating details. Confirm explicitly, manage previous and upcoming visits and request support.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - They register or sign in and resume (Priority P1)

**Primary outcome** · The same selection is shown with current price and terms for explicit review.

**Why this priority** · Complete and retrieve a visit in both languages.

**Independent Test** Start with a guest who chose a branch, visit type and time. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given a guest who chose a branch, visit type and time, when they register or sign in and resume, then the same selection is shown with current price and terms for explicit review.

### User Story 2 - They reopen their upcoming visits (Priority P1)

**Recovery and competing actions** · The committed reference appears once or the unresolved outcome remains clearly pending.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a patient who sees a timeout after confirming. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a patient who sees a timeout after confirming, when they reopen their upcoming visits, then the committed reference appears once or the unresolved outcome remains clearly pending.

### User Story 3 - The previous patient’s detail link is opened (Priority P2)

**Authority and failure boundary** · No other history appears and the new patient must select a visit again.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with an account switch during review. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given an account switch during review, when the previous patient’s detail link is opened, then no other history appears and the new patient must select a visit again.

### Edge Cases

- An account switch during review. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that the same selection is shown with current price and terms for explicit review (story 1).
- **FR-002** Ensure that the committed reference appears once or the unresolved outcome remains clearly pending (story 2).
- **FR-003** Ensure that no other history appears and the new patient must select a visit again (story 3).
- **FR-004** Support profile completion, upcoming and previous visits, detail, move and cancellation with visible consequences.
- **FR-005** Show beneficiary, practitioner, branch, full local date, time, fee and terms before acceptance.
- **FR-006** Keep a direct support route during assistant failure and restore safe search choices after conflicts.
- **FR-007** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A guest selection is tentative. A review binds the current patient and terms. A confirmed receipt has a reference, status and allowed next actions.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** At least 90% unaided completion per language, verified receipt and recovery on lost response.
- **SC-002** At least 9 of 10 participants per language complete booking unaided within three minutes, at least 90% can change and cancel and zero users see foreign history.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 003, 005, 007, 009. Self-service only in pilot. Family authority, checkout and reminders stay behind 018, 016 and 015. Support integration must pass before pilot.

[risk register](../../docs/master/RISK_REGISTER.md) · D01, D03, D04, D05 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
