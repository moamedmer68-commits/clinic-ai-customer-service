# Feature Specification: Validate a controlled pilot

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** PIL-01 · P1 · programme phase 15. Assess one consented cohort and sign its outcome.

Progress one signed cohort at a time with measurement and rollback authority.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The team rehearses two branches and a doctor shared with a synthetic practice (Priority P1)

**Primary outcome** · Manual Arabic and English booking, cash, support and rollback are demonstrated before exposure.

**Why this priority** · Assess one consented cohort and sign its outcome.

**Independent Test** Start with a named pilot owner with one staffed practice and written clearance. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given a named pilot owner with one staffed practice and written clearance, when the team rehearses two branches and a doctor shared with a synthetic practice, then manual Arabic and English booking, cash, support and rollback are demonstrated before exposure.

### User Story 2 - The owner reviews the next cohort (Priority P1)

**Recovery and competing actions** · Expansion remains on hold until both duration and volume pass and a new decision is signed.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a wave with strong conversion but too few confirmed visits. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a wave with strong conversion but too few confirmed visits, when the owner reviews the next cohort, then expansion remains on hold until both duration and volume pass and a new decision is signed.

### User Story 3 - The on-call lead freezes the wave (Priority P2)

**Authority and failure boundary** · New exposure stops, staff protect existing visits and reconciliation precedes any restart.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with a suspected leak, duplicate visit or false receipt. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given a suspected leak, duplicate visit or false receipt, when the on-call lead freezes the wave, then new exposure stops, staff protect existing visits and reconciliation precedes any restart.

### Edge Cases

- A suspected leak, duplicate visit or false receipt. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that manual Arabic and English booking, cash, support and rollback are demonstrated before exposure (story 1).
- **FR-002** Ensure that expansion remains on hold until both duration and volume pass and a new decision is signed (story 2).
- **FR-003** Ensure that new exposure stops, staff protect existing visits and reconciliation precedes any restart (story 3).
- **FR-004** Advance only from one to three to ten clinics with separate written approval.
- **FR-005** Use cash at the clinic and keep optional assistance off.
- **FR-006** Count real distinct confirmations, lost times, assisted completions and interrupted journeys separately.
- **FR-007** Collect bilingual feedback with consent and hide small groups.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A wave identifies approved practices, build, start, owner and rollback lead. A scorecard links consented aggregate measurements and exceptions to a signed decision.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Each cohort meets stability and volume thresholds with explicit go decision.
- **SC-002** Each wave has at least seven stable days and 50 distinct confirmed visits, zero isolation or overlap incidents and one explicit owner decision before expansion.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 023. Use synthetic scorecards until separate written pilot approval. Require at least 90% unaided completion per language before exposure. Later extensions repeat readiness and a relevant canary. Regular deployment percentages are separate.

[risk register](../../docs/master/RISK_REGISTER.md) · D01, D03, D04, D05, D07, D08 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
