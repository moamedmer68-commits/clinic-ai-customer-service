# Feature Specification: Administer the platform

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** ADM-01 · P2 · programme phase 12. Review one privileged decision with evidence and rollback.

Complete platform overview, verification, directories, users, limits, flags, alerts, billing monitors and privacy oversight.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - They attempt approval and another authorised reviewer then decides (Priority P1)

**Primary outcome** · Self-approval fails and the independent decision records its reason and effects.

**Why this priority** · Review one privileged decision with evidence and rollback.

**Independent Test** Start with a super admin reviewing a suspension they proposed. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given a super admin reviewing a suspension they proposed, when they attempt approval and another authorised reviewer then decides, then self-approval fails and the independent decision records its reason and effects.

### User Story 2 - They submit a low-contrast theme and try to enable the service (Priority P1)

**Recovery and competing actions** · The unsafe theme is refused and the platform restriction remains in force.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a clinic owner requesting a theme change while the platform has stopped a service. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a clinic owner requesting a theme change while the platform has stopped a service, when they submit a low-contrast theme and try to enable the service, then the unsafe theme is refused and the platform restriction remains in force.

### User Story 3 - The temporary grant expires (Priority P2)

**Authority and failure boundary** · Only permitted masked metadata remains and no private conversation is accessible.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with a support operator viewing alerts and an assigned case. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given a support operator viewing alerts and an assigned case, when the temporary grant expires, then only permitted masked metadata remains and no private conversation is accessible.

### Edge Cases

- A support operator viewing alerts and an assigned case. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that self-approval fails and the independent decision records its reason and effects (story 1).
- **FR-002** Ensure that the unsafe theme is refused and the platform restriction remains in force (story 2).
- **FR-003** Ensure that only permitted masked metadata remains and no private conversation is accessible (story 3).
- **FR-004** Provide overview, verification, account and clinic directories, taxonomy, plan revisions, limits, health, alerts, retention oversight and restricted audit exports.
- **FR-005** Require fresh verification and independent approval for sensitive changes.
- **FR-006** Show before and after values, affected clinics, expiry and rollback choices.
- **FR-007** Keep support separate from unrestricted administration.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A platform decision has a requester, reviewer, reason and scope. A switch restricts a service. A support grant belongs to one active case. A theme contains approved brand choices.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Every sensitive action attributable, no routine cross-tenant patient data or self-approval.
- **SC-002** Every sensitive decision in 20 trials has a distinct reviewer, reason and traceable revision, with zero patient details in ordinary platform views and zero permanent support grants.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 006, 013, 024. Metric contracts from phases 9–11 may use fixtures. 021 owns aggregate calculations and moderation. No dependency on active AI or live billing to operate the early safety controls.

[risk register](../../docs/master/RISK_REGISTER.md) · D01, D02, D04, D05, D07, D08 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
