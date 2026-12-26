# Feature Specification: Verify the clinic directory

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** ORG-01 + ORG-02 · P1 · programme phase 4. Approve and unpublish one clinic and its assignments.

Allow an owner or doctor to apply for a clinic. Verify each professional, branch and facility before publishing with audit and renewal. Configure branches, roster, photos, qualifications, specialties, fees, follow-up duration, invitations and public preview.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - An independent reviewer approves only one complete file (Priority P1)

**Primary outcome** · Only the verified professional and approved location can appear publicly.

**Why this priority** · Approve and unpublish one clinic and its assignments.

**Independent Test** Start with a founder with two branches and two doctors sharing a name. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given a founder with two branches and two doctors sharing a name, when an independent reviewer approves only one complete file, then only the verified professional and approved location can appear publicly.

### User Story 2 - A manager edits a service, follow-up fee or photo (Priority P1)

**Recovery and competing actions** · Preview shows the effective revision in the chosen practice only.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a doctor working at two practices. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a doctor working at two practices, when a manager edits a service, follow-up fee or photo, then preview shows the effective revision in the chosen practice only.

### User Story 3 - The licence lapses or the clinic is suspended (Priority P2)

**Authority and failure boundary** · New bookings stop immediately and staff retain an authorised continuity list.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with an expiring licence and booked patients. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given an expiring licence and booked patients, when the licence lapses or the clinic is suspended, then new bookings stop immediately and staff retain an authorised continuity list.

### Edge Cases

- An expiring licence and booked patients. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that only the verified professional and approved location can appear publicly (story 1).
- **FR-002** Ensure that preview shows the effective revision in the chosen practice only (story 2).
- **FR-003** Ensure that new bookings stop immediately and staff retain an authorised continuity list (story 3).
- **FR-004** Let an owner or doctor resume an application and correct rejected evidence without gaining a workplace role.
- **FR-005** Check qualifications, specialty, location, assignment dates, hours and effective fees before publication.
- **FR-006** Require an outside reviewer and renewal evidence.
- **FR-007** Reject ambiguous schedule imports.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

Applications collect private evidence. Approved doctors have dated practice assignments. Each offered visit type has a duration, branch and price period.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Same-name identities distinct, unpublished records excluded, second reviewer decides.
- **SC-002** Only active associated doctor services and reviewed effective prices visible.
- **SC-003** Across two branches, two namesakes and a shared doctor, zero pending or expired listings appear and disabling one clinic preserves every unaffected listing.
- **SC-004** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 001, 003, 004, 005. 004 owns invite effects and 008 owns publication of time. Directory approval alone cannot create capacity.

[risk register](../../docs/master/RISK_REGISTER.md) · D01, D02, D03, D04, D05 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
