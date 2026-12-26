# Feature Specification: Review and measure outcomes

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** ADM-02 · P2 · programme phase 12. Publish an eligible review and a suppressed aggregate.

Show doctor performance, revenue, staff and platform summaries, AI usage and verified reviews with complaint moderation.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - They submit a rating and attempt another (Priority P1)

**Primary outcome** · One review enters moderation and unverified feedback never changes a public score.

**Why this priority** · Publish an eligible review and a suppressed aggregate.

**Independent Test** Start with a patient with one completed visit. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given a patient with one completed visit, when they submit a rating and attempt another, then one review enters moderation and unverified feedback never changes a public score.

### User Story 2 - A reviewer handles the report and an appeal follows (Priority P1)

**Recovery and competing actions** · The decision and reason are recorded and the doctor cannot delete criticism.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a doctor contesting a published review. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a doctor contesting a published review, when a reviewer handles the report and an appeal follows, then the decision and reason are recorded and the doctor cannot delete criticism.

### User Story 3 - They compare a total, drill-down and export (Priority P2)

**Authority and failure boundary** · Small and inferable groups remain suppressed on every surface.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with a manager requesting a tiny filtered group. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given a manager requesting a tiny filtered group, when they compare a total, drill-down and export, then small and inferable groups remain suppressed on every surface.

### Edge Cases

- A manager requesting a tiny filtered group. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that one review enters moderation and unverified feedback never changes a public score (story 1).
- **FR-002** Ensure that the decision and reason are recorded and the doctor cannot delete criticism (story 2).
- **FR-003** Ensure that small and inferable groups remain suppressed on every surface (story 3).
- **FR-004** Accept one 1–5 rating per verified completed visit.
- **FR-005** Withhold sensitive text, explain moderation and provide a complaint and appeal path.
- **FR-006** Show attendance, performance, staff activity, revenue, growth, settlement and assistant use by permitted scope with currency, period and freshness.
- **FR-007** Offer table equivalents to charts.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A review links to a completed visit. A moderation case records reason and reviewer. A report groups permitted events by scope, time, measure and currency.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Reconcile to ledger, suppress small cohorts and prevent duplicate or ineligible reviews.
- **SC-002** Across 30 completed, cancelled and absent visits zero ineligible or duplicated ratings publish, no protected group is reconstructable and totals match the reconciled ledger to the minor unit.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 012, 013, 020, 024. Metrics consume phase 9–11 contracts with disabled domains marked unavailable. 017 consumes only approved review summaries. Moderation staffing, thresholds and publication clearance require approval.

[risk register](../../docs/master/RISK_REGISTER.md) · D04, D05, D07 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
