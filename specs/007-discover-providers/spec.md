# Feature Specification: Discover verified providers

**Feature Branch** `feature/007-discover-providers` · **Created** 2026-12-26 · **Status** Isolated local development authorized, independent acceptance pending

**Input** CAT-01 · P1 · programme phase 5. Find and compare two approved doctors without login.

Guest discovery by doctor, clinic, specialty, governorate, area, gender preference, price and available date. Compare matching services, sort and share.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - They combine specialty, doctor or clinic name, governorate, area, gender preference, fee and date (Priority P1)

**Primary outcome** · Matching verified choices show the selected service and practice.

**Why this priority** · Find and compare two approved doctors without login.

**Independent Test** Start with a guest searching in Arabic or English. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given a guest searching in Arabic or English, when they combine specialty, doctor or clinic name, governorate, area, gender preference, fee and date, then matching verified choices show the selected service and practice.

### User Story 2 - A guest compares them and returns from a profile (Priority P1)

**Recovery and competing actions** · References and comparable prices remain distinct and filters survive.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with two namesakes offering different visit types. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given two namesakes offering different visit types, when a guest compares them and returns from a profile, then references and comparable prices remain distinct and filters survive.

### User Story 3 - A visitor follows it (Priority P2)

**Authority and failure boundary** · No booking action or private detail appears and another search remains available.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with a printed clinic code for a suspended practice. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given a printed clinic code for a suspended practice, when a visitor follows it, then no booking action or private detail appears and another search remains available.

### Edge Cases

- A printed clinic code for a suspended practice. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that matching verified choices show the selected service and practice (story 1).
- **FR-002** Ensure that references and comparable prices remain distinct and filters survive (story 2).
- **FR-003** Ensure that no booking action or private detail appears and another search remains available (story 3).
- **FR-004** Allow browsing and sorting without signing in or using chat.
- **FR-005** Rank eligible exact names, aliases and specialty before area and earliest verified time, with a stable tie-break.
- **FR-006** Exclude missing fees from price comparisons.
- **FR-007** Offer a public clinic page and printable code without personal information.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A listing joins a published doctor, branch and offering. A comparison holds public references and one comparable visit type. A time suggestion is indicative.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** All 50 approved bilingual alias fixtures resolve within top five, clear unavailable state, no unpublished facts.
- **SC-002** All 50 approved bilingual searches place the expected alias in the first five, 95% return within 500 ms and no suspended result survives refresh.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 005, 006. The [owner decision](../../docs/master/OWNER_RATIFICATION_0.3.0.md) authorizes the pinned 006 contract and synthetic schedule fixtures in isolation while 008 develops. Enable date filters only with live 008. Defer maps and insurer filters to 017 and verified rating filters to 021. Exclude sponsored rank.

[risk register](../../docs/master/RISK_REGISTER.md) · D01, D03, D04 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
