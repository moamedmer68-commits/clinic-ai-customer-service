# Feature Specification: Deliver queue updates

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** MSG-01 · P2 · programme phase 10. Offer one released slot and privately track the queue.

Consent-based reminders, failure visibility, opt-in offers, arrival numbers, private wait tracking and delay updates.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Both desks initiate matching (Priority P1)

**Primary outcome** · Only the oldest eligible entry in the approved priority receives a time-limited invitation to review.

**Why this priority** · Offer one released slot and privately track the queue.

**Independent Test** Start with two eligible patients waiting for one released time. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given two eligible patients waiting for one released time, when both desks initiate matching, then only the oldest eligible entry in the approved priority receives a time-limited invitation to review.

### User Story 2 - They reconnect after a missed update (Priority P1)

**Recovery and competing actions** · Only their current number, position and freshness appear or they are asked to refresh.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a checked-in patient with a stale connection. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a checked-in patient with a stale connection, when they reconnect after a missed update, then only their current number, position and freshness appear or they are asked to refresh.

### User Story 3 - The worker checks the next attempt (Priority P2)

**Authority and failure boundary** · No repeat is sent and the desk can distinguish failure from delivery.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with a recipient withdrawing permission after an uncertain delivery. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given a recipient withdrawing permission after an uncertain delivery, when the worker checks the next attempt, then no repeat is sent and the desk can distinguish failure from delivery.

### Edge Cases

- A recipient withdrawing permission after an uncertain delivery. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that only the oldest eligible entry in the approved priority receives a time-limited invitation to review (story 1).
- **FR-002** Ensure that only their current number, position and freshness appear or they are asked to refresh (story 2).
- **FR-003** Ensure that no repeat is sent and the desk can distinguish failure from delivery (story 3).
- **FR-004** Offer verified SMS, email and web push preferences by purpose, quiet hours, opt-out, read status and delay notices.
- **FR-005** Allow join, decline, leave and expiry.
- **FR-006** Issue one number per arrival, show a range only with reliable evidence and hide names publicly.
- **FR-007** Notify staff of upcoming credential expiry without depending on delivery for unpublishing.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A waiting entry has a range and priority. An offer has a deadline. A ticket represents an arrival. A message records purpose, channel and delivery state.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** No duplicate offer or misdelivered notice, expired offers confer no capacity.
- **SC-002** Replay 100 events with zero duplicate offers or disclosed names, stop every revoked viewer and expose every exhausted attempt to authorised staff.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 009, 010, 011, 012, 013, 024. 012 owns check-in. Optional external channels need individual consent and approval. WhatsApp is separately gated in 022.

[risk register](../../docs/master/RISK_REGISTER.md) · D03, D04, D05 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
