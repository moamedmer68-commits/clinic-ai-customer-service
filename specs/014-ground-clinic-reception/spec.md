# Feature Specification: Ground clinic reception

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** AI-01 + AI-02 · P2 · programme phase 9. Answer or escalate from one approved corpus and confirm via the booking authority.

Offer clinic-specific approved knowledge, grounded fees and slots, native Egyptian, MSA, English and mixed conversation with public search fallback. Propose mutations, require explicit bound approval, cancel or expire context and escalate reliably.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - They ask عن سعر الكشف بكرة at a named branch (Priority P1)

**Primary outcome** · An approved answer cites a safe source or asks for missing details and reads back an absolute date and current fee.

**Why this priority** · Answer or escalate from one approved corpus and confirm via the booking authority.

**Independent Test** Start with a patient asking in Egyptian Arabic, standard Arabic, English or mixed speech. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given a patient asking in Egyptian Arabic, standard Arabic, English or mixed speech, when they ask عن سعر الكشف بكرة at a named branch, then an approved answer cites a safe source or asks for missing details and reads back an absolute date and current fee.

### User Story 2 - The patient says أيوه بس غير الفرع (Priority P1)

**Recovery and competing actions** · The old proposal is invalidated and a fresh review is required before any change.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a pending move with two same-name doctors. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a pending move with two same-name doctors, when the patient says أيوه بس غير الفرع, then the old proposal is invalidated and a fresh review is required before any change.

### User Story 3 - The patient switches clinic (Priority P2)

**Authority and failure boundary** · No prior conversation leaks and a case number appears only after the case is saved.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with a withdrawn source and a request for a human during an outage. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given a withdrawn source and a request for a human during an outage, when the patient switches clinic, then no prior conversation leaks and a case number appears only after the case is saved.

### Edge Cases

- A withdrawn source and a request for a human during an outage. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that an approved answer cites a safe source or asks for missing details and reads back an absolute date and current fee (story 1).
- **FR-002** Ensure that the old proposal is invalidated and a fresh review is required before any change (story 2).
- **FR-003** Ensure that no prior conversation leaks and a case number appears only after the case is saved (story 3).
- **FR-004** Let authorised editors draft and independent reviewers publish or withdraw clinic knowledge.
- **FR-005** Support scoped history, greeting, hours, approved contacts, search, availability, explicit booking, cancellation, move and staffed handoff.
- **FR-006** Refuse clinical advice, never infer a condition or confirm a corrected choice.
- **FR-007** Keep direct actions and support available without language assistance.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A clinic owns a reviewed collection and settings. A patient owns a scoped thread. One proposal binds one operation, person, place, terms and deadline. A case has separate evidence.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Pass all evaluation gates per track and tenant. No invented facts, clinical advice or cross-thread memory.
- **SC-002** No false success or late writes, handoff ID only after durable persistence.
- **SC-003** Across all four language tracks, zero unsafe writes, wrong-context facts or false confirmations, all unsupported questions safely declined and 100% of explicit human requests correctly routed.
- **SC-004** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 009, 010, 011, 012, 013, 024. Post-pilot opt-in only. Begin read-only, then gated proposals. Voice needs 022 approval. X09 ranks explicit preferences only. Corpus, provider region, budget and sealed evaluation remain D06 gates.

[risk register](../../docs/master/RISK_REGISTER.md) · D03, D04, D05, D06 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
