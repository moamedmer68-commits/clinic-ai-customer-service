# Feature Specification: Connect one approved channel

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** EXT-01 · P3 · programme phase 13. Approve one connector only. Repeat separately for each extension.

Gate messaging, calendar, insurance, voice, branded clients and mobile extensions independently by consent, demand and cost.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - They inspect the proposed fields and consent to a limited trial (Priority P1)

**Primary outcome** · Only the approved purpose and scope are connected and the clinic retains a manual path.

**Why this priority** · Approve one connector only. Repeat separately for each extension.

**Independent Test** Start with an owner choosing one independently reviewed connection. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given an owner choosing one independently reviewed connection, when they inspect the proposed fields and consent to a limited trial, then only the approved purpose and scope are connected and the clinic retains a manual path.

### User Story 2 - A second copy arrives with conflicting content (Priority P1)

**Recovery and competing actions** · The original effect remains unique and the conflict goes to review.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a partner resending the same event. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a partner resending the same event, when a second copy arrives with conflicting content, then the original effect remains unique and the conflict goes to review.

### User Story 3 - The former connection tries to synchronise again (Priority P2)

**Authority and failure boundary** · No further write succeeds and revocation and deletion evidence remain available.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with a clinic disconnecting during a queued transfer. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given a clinic disconnecting during a queued transfer, when the former connection tries to synchronise again, then no further write succeeds and revocation and deletion evidence remain available.

### Edge Cases

- A clinic disconnecting during a queued transfer. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that only the approved purpose and scope are connected and the clinic retains a manual path (story 1).
- **FR-002** Ensure that the original effect remains unique and the conflict goes to review (story 2).
- **FR-003** Ensure that no further write succeeds and revocation and deletion evidence remain available (story 3).
- **FR-004** Show purpose, shared fields, cost, expiry, preview and disconnect before activation.
- **FR-005** Require separate demand, privacy, cost, fallback and safety approval for every candidate.
- **FR-006** Preserve direct booking and manual support on partner failure.
- **FR-007** Never treat a partner event as patient consent to a change.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A connection binds one audience, provider, consent and minimum rights. A receipt records the partner event, version and result. A withdrawal closes access and tracks deletion.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Sandbox receipt and revocation test per connector before enabling.
- **SC-002** In a single selected sandbox, 100 replayed events cause no duplicate effect, 20 withdrawals allow zero later writes and the unrelated clinic remains available.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 015, 020, 024. Use 015 and 020 as the communications example. Require phase 11 only for financial dependencies. No vendor selected. Each connector, native client, telemedicine or voice programme needs separate approval and estimation.

[risk register](../../docs/master/RISK_REGISTER.md) · D04, D05, D08, D09 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
