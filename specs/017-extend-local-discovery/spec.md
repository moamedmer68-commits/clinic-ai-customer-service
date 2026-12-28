# Feature Specification: Extend local discovery

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** CAT-02 · P2 · programme phase 5. Test area fallback and insurer validity after pilot.

Add proximity, maps and insurance network filtering. Add rating and review filters when verified reviews ship in phase 12.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - They choose a governorate and area manually (Priority P1)

**Primary outcome** · The same eligible practices remain available in an accessible list.

**Why this priority** · Test area fallback and insurer validity after pilot.

**Independent Test** Start with a visitor refusing location access. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given a visitor refusing location access, when they choose a governorate and area manually, then the same eligible practices remain available in an accessible list.

### User Story 2 - A patient filters by network (Priority P1)

**Recovery and competing actions** · Only current branch terms and an effective date appear without an individual coverage promise.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with an insurer agreement expiring at one branch. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given an insurer agreement expiring at one branch, when a patient filters by network, then only current branch terms and an effective date appear without an individual coverage promise.

### User Story 3 - A visitor returns to results (Priority P2)

**Authority and failure boundary** · Location-free browsing works and unsupported rating filters remain hidden.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with an unavailable map or unverified review summary. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given an unavailable map or unverified review summary, when a visitor returns to results, then location-free browsing works and unsupported rating filters remain hidden.

### Edge Cases

- An unavailable map or unverified review summary. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that the same eligible practices remain available in an accessible list (story 1).
- **FR-002** Ensure that only current branch terms and an effective date appear without an individual coverage promise (story 2).
- **FR-003** Ensure that location-free browsing works and unsupported rating filters remain hidden (story 3).
- **FR-004** Offer proximity only after consent and a usable alternative without it.
- **FR-005** Keep precise coordinates out of history, analytics and shared links.
- **FR-006** Filter by verified published ratings only when available.
- **FR-007** Show list equivalents for markers and preserve other search criteria.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A nearby request temporarily supplies coordinates. A network acceptance links one insurer to one branch for a specific period. A published rating is a separate optional signal.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Manual area works without geolocation, no personal coverage guarantee or unverified rating.
- **SC-002** Across 20 allowed, denied and interrupted searches, zero retained precise locations, expired network matches or unsupported coverage and rating claims.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 007, 024. P2 even though discovery belongs to phase 5. Ratings require 021 only for that facet. 022 owns any live eligibility connector. No payer promise or automatic location request.

[risk register](../../docs/master/RISK_REGISTER.md) · D04, D09 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
