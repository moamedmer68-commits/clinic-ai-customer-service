# Feature Specification: Rehearse release and recovery

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** REL-01 · P0 · programme phase 14. Restore, reconcile, exercise outage and measure targets.

Prove security, performance, bilingual accessibility, legal review, protected migration, restore and graceful failure for each release.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - An optional provider fails during peak traffic (Priority P1)

**Primary outcome** · Patients can still discover, book and recover a receipt while staff can accept help requests.

**Why this priority** · Restore, reconcile, exercise outage and measure targets.

**Independent Test** Start with a release reviewer with a frozen candidate and a synthetic two-clinic workload. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given a release reviewer with a frozen candidate and a synthetic two-clinic workload, when an optional provider fails during peak traffic, then patients can still discover, book and recover a receipt while staff can accept help requests.

### User Story 2 - They restore an isolated copy and reconcile lost responses (Priority P1)

**Recovery and competing actions** · Receipts and revocations agree with evidence and no delivery or charge repeats.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a recovery team facing loss of the primary store. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a recovery team facing loss of the primary store, when they restore an isolated copy and reconcile lost responses, then receipts and revocations agree with evidence and no delivery or charge repeats.

### User Story 3 - An operator requests promotion (Priority P2)

**Authority and failure boundary** · The evidence records a hold and the previous compatible release stays in place.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with an unresolved high finding or an untested control. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given an unresolved high finding or an untested control, when an operator requests promotion, then the evidence records a hold and the previous compatible release stays in place.

### Edge Cases

- An unresolved high finding or an untested control. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that patients can still discover, book and recover a receipt while staff can accept help requests (story 1).
- **FR-002** Ensure that receipts and revocations agree with evidence and no delivery or charge repeats (story 2).
- **FR-003** Ensure that the evidence records a hold and the previous compatible release stays in place (story 3).
- **FR-004** Require a versioned security, privacy, accessibility, bilingual acceptance, capacity, migration and recovery report.
- **FR-005** Exercise least privilege, direct and browser routes, alarms and rollback with a named responder.
- **FR-006** Explain every excluded optional scenario and require a signed scope ruling before deferring historical assistant gates.
- **FR-007** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A candidate has a fixed revision, enabled surfaces and evidence manifest. A recovery record binds a restore point, loss window, elapsed time, exceptions and owner.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Meet published SLOs, approved risk review, no open high release gaps.
- **SC-002** Recovery loses at most five minutes of data and restores service within 60 minutes, with zero unexplained missing receipts, unresolved high or critical findings or repeated side effects.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 002, 010, 011, 012, 013. Requires all pilot phases 1–8. Repeat this gate for each enabled extension. Account for every T01–T24 scenario, separating disabled portions with signed scope decisions. This is no authority to deploy.

[risk register](../../docs/master/RISK_REGISTER.md) · D01, D02, D03, D04, D05, D06, D07, D08 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
