# Feature Specification: Secure account lifecycle

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** IAM-01 · P0 · programme phase 2. Register, recover and revoke a single identity.

Allow direct patient self-registration, profile and login, recovery, device management, optional patient MFA and mandatory privileged step-up.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - They register and open their own profile (Priority P1)

**Primary outcome** · They enter immediately without staff review or access to relatives.

**Why this priority** · Register, recover and revoke a single identity.

**Independent Test** Start with a new patient with a shared family phone. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given a new patient with a shared family phone, when they register and open their own profile, then they enter immediately without staff review or access to relatives.

### User Story 2 - They reset once and try the same recovery link again (Priority P1)

**Recovery and competing actions** · The link fails and both old sessions lose access.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a patient with two signed-in devices. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a patient with two signed-in devices, when they reset once and try the same recovery link again, then the link fails and both old sessions lose access.

### User Story 3 - They request an elevated action (Priority P2)

**Authority and failure boundary** · A second factor is required and a patient session cannot substitute.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with a privileged operator with only a password. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given a privileged operator with only a password, when they request an elevated action, then a second factor is required and a patient session cannot substitute.

### Edge Cases

- A privileged operator with only a password. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that they enter immediately without staff review or access to relatives (story 1).
- **FR-002** Ensure that the link fails and both old sessions lose access (story 2).
- **FR-003** Ensure that a second factor is required and a patient session cannot substitute (story 3).
- **FR-004** Offer sign-in, sign-out, password change, optional patient second factor, protected recovery and individual device removal.
- **FR-005** Give the same recovery response for unknown accounts.
- **FR-006** Preserve the review state of unresolved legacy accounts.
- **FR-007** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

An account owns credentials, factors and named device sessions. An expiring challenge belongs to one purpose and recipient.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Registration creates authenticated subject without staff review, used reset and revoked sessions fail.
- **SC-002** All 20 paired recovery trials produce one use at most, no account disclosure and zero successful reads on a revoked device after withdrawal.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 001. Direct patient signup remains independent of staff onboarding. Privacy intake links to 011 and reviewed legacy imports to 002.

[risk register](../../docs/master/RISK_REGISTER.md) · D02, D04 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
