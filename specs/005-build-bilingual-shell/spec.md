# Feature Specification: Build the bilingual shell

**Feature Branch** `feature/005-build-bilingual-shell` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** UX-01 · P0 · programme phase 3. Bilingual shell and accessible component samples.

Support Arabic RTL, English LTR and mixed names on mobile, tablet and desktop with accessible controls and recoverable network states.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - They switch to English halfway through a sample review (Priority P1)

**Primary outcome** · Selection, local time, reading order and focus survive without submitting.

**Why this priority** · Bilingual shell and accessible component samples.

**Independent Test** Start with an Arabic-speaking patient on a 320 px phone. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given an Arabic-speaking patient on a 320 px phone, when they switch to English halfway through a sample review, then selection, local time, reading order and focus survive without submitting.

### User Story 2 - They open a row, encounter an error and dismiss the dialog (Priority P1)

**Recovery and competing actions** · The issue is announced and focus returns to the original row.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a receptionist using a keyboard and screen reader. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a receptionist using a keyboard and screen reader, when they open a row, encounter an error and dismiss the dialog, then the issue is announced and focus returns to the original row.

### User Story 3 - The previous screen finishes loading (Priority P2, mandatory for private views)

**Authority and failure boundary** · Old private content stays hidden and a safe retry is offered.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with a workspace switch during a delayed response. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given a workspace switch during a delayed response, when the previous screen finishes loading, then old private content stays hidden and a safe retry is offered.

4. Given logout, expiry or a return to the first clinic, when an older success or failure arrives, then no prior content, announcement or draft reappears.
5. Given an uncertain confirmation, when the user switches language or retries, then status can be checked without repeating the action. Only verified sample evidence may show success.

### Edge Cases

- A workspace switch during a delayed response. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that selection, local time, reading order and focus survive without submitting (story 1).
- **FR-002** Ensure that the issue is announced and focus returns to the original row, or the next visible row then list heading if removed (story 2).
- **FR-003** Ensure that old private content stays hidden and a safe retry is offered (story 3).
- **FR-004** Provide public search navigation, patient tabs, staff workspace and separate admin navigation.
- **FR-005** Show loading, empty, error, success, stale and denied states.
- **FR-006** Support enlarged text, reduced motion, touch, keyboard and a list alternative to calendars.
- **FR-007** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. The owning backend must preserve a minimal decision record for sensitive actions. Demonstrate this boundary with synthetic allow and deny results in memory only. Withhold private content when required evidence is unavailable.

### Key Entities

A route has an audience, purpose, title and return point. A scoped review has current terms, a choice, an intent and an independently verified sample outcome. A component state includes language, selection, focus target, feedback and freshness.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Zero unresolved WCAG 2.2 AA failures across all delivered samples, no clipped action or keyboard dead end.
- **SC-002** At 320, 360, 600, 900, 1200, 1440 and 1600 pixels in both directions, zero clipped actions, critical or serious accessibility findings or lost choices.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.
- **SC-004** On the controlled cold mobile rehearsal in each language, target p75 LCP ≤2.5 s, INP ≤200 ms and CLS ≤0.1. Record the profile and sample count.

## Assumptions

Only a synthetic gallery is in scope. The 77 routes consume the patterns later. No dependency on 001 delivery, server writes or production data. Dependencies · Phase 0 and frozen samples. Freeze interaction samples after baseline review. Brand approval and complete page delivery stay with the owner and individual feature teams.

[risk register](../../docs/master/RISK_REGISTER.md) · D01, D02 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
