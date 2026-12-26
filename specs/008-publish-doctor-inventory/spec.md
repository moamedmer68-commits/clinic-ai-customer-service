# Feature Specification: Publish doctor inventory

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** APT-01 · P0 · programme phase 6. Publish bounded schedule across two practices.

Maintain local hours, availability, holidays, buffers, exceptions and urgent closures across every verified assignment.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A second practice publishes overlapping time (Priority P1)

**Primary outcome** · The conflict is withheld without revealing the other practice.

**Why this priority** · Publish bounded schedule across two practices.

**Independent Test** Start with a shared doctor with weekly local hours and travel buffers. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given a shared doctor with weekly local hours and travel buffers, when a second practice publishes overlapping time, then the conflict is withheld without revealing the other practice.

### User Story 2 - They preview exceptions before publishing (Priority P1)

**Recovery and competing actions** · A missing hour is rejected and a repeated hour requires an explicit offset.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a scheduler choosing a holiday or ambiguous clock change. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a scheduler choosing a holiday or ambiguous clock change, when they preview exceptions before publishing, then a missing hour is rejected and a repeated hour requires an explicit offset.

### User Story 3 - A patient tries to reserve while existing visits are affected (Priority P2)

**Authority and failure boundary** · New offers stop and staff receive an accountable resolution list.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with a doctor closing a branch during a shift. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given a doctor closing a branch during a shift, when a patient tries to reserve while existing visits are affected, then new offers stop and staff receive an accountable resolution list.

### Edge Cases

- A doctor closing a branch during a shift. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that the conflict is withheld without revealing the other practice (story 1).
- **FR-002** Ensure that a missing hour is rejected and a repeated hour requires an explicit offset (story 2).
- **FR-003** Ensure that new offers stop and staff receive an accountable resolution list (story 3).
- **FR-004** Apply emergency closure before ordinary closure, extra hours and weekly hours.
- **FR-005** Respect service lengths, breaks, holidays and travel.
- **FR-006** Publish a rolling 60-day proposal and withhold unresolved dates.
- **FR-007** Require an explicit reopening and supervised changes to existing visits.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A recurring rule belongs to a dated assignment. An exception overrides a local interval. A candidate time includes service, price revision and buffered occupancy.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Zero overlapping publication or commitments, affected visits assigned for resolution.
- **SC-002** For two practices and 60 local dates, zero conflicting cross-location offers, every closure case has an owner and 95% of slot views complete within 350 ms.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 001, 003, 004, 006. 009 owns the final capacity decision. Quotes and schedule previews confer no reservation. Keep closure handling available without reminders or a model.

[risk register](../../docs/master/RISK_REGISTER.md) · D03, D05 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
