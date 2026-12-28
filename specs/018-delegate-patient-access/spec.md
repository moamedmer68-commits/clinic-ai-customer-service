# Feature Specification: Delegate patient access

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** PAT-03 · P2 · programme phase 7. Withdraw delegation before confirmation. Favorites can ship separately.

Save doctors and book for a permitted family member with visible subject and revocable evidence.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - They remove a saved doctor (Priority P1)

**Primary outcome** · The change affects only their own list and leaves visits untouched.

**Why this priority** · Withdraw delegation before confirmation. Favorites can ship separately.

**Independent Test** Start with a patient with two favorite doctors. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given a patient with two favorite doctors, when they remove a saved doctor, then the change affects only their own list and leaves visits untouched.

### User Story 2 - They select the beneficiary and review a visit (Priority P1)

**Recovery and competing actions** · The correct name and permitted actions remain visible through confirmation.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a verified delegate with booking rights for one person. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a verified delegate with booking rights for one person, when they select the beneficiary and review a visit, then the correct name and permitted actions remain visible through confirmation.

### User Story 3 - The former delegate tries to confirm or read the visit (Priority P2)

**Authority and failure boundary** · Both requests fail immediately without changing the beneficiary’s appointment.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with a grant withdrawn while review is open. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given a grant withdrawn while review is open, when the former delegate tries to confirm or read the visit, then both requests fail immediately without changing the beneficiary’s appointment.

### Edge Cases

- A grant withdrawn while review is open. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that the change affects only their own list and leaves visits untouched (story 1).
- **FR-002** Ensure that the correct name and permitted actions remain visible through confirmation (story 2).
- **FR-003** Ensure that both requests fail immediately without changing the beneficiary’s appointment (story 3).
- **FR-004** Require reviewed evidence, rights, expiry and explicit subject selection for every delegation.
- **FR-005** Show who is acting and for whom.
- **FR-006** Permit revocation without contacting the delegate.
- **FR-007** Do not inherit messages, payment records, exports or unrelated family permissions.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A beneficiary grants limited rights to a verified person for a finite period. A favorite belongs to the patient who saved the doctor.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** A revoked delegate can neither read nor change a visit, no implicit family access.
- **SC-002** Across 20 revocation races no read or change succeeds after withdrawal and no favorite becomes visible to a delegate.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 010, 011, 024. Favorites can ship separately after pilot. No implicit guardian, minor or adult authority. Eligible relationships and evidence reviewers remain legal and product gates.

[risk register](../../docs/master/RISK_REGISTER.md) · D02, D03, D04 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
