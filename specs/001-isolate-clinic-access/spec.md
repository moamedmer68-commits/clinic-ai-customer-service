# Feature Specification: Isolate clinic access

**Feature Branch** `feature/001-isolate-clinic-access` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** Allow independent Egyptian clinics to share a platform without sharing private records. First milestone of the [master plan](../../MASTER_PLAN.md).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See only my assigned branch (Priority P1)

A receptionist opens the authorised branch roster and recognises their workplace. The first useful result is confidence that another practice is invisible.

**Independent Test** Give a receptionist in clinic A access to East only. Seed East, West and clinic B with distinct private roster entries.

**Acceptance Scenarios**

1. Given an active East assignment, when listing branches and opening East, then only East and its permitted details appear.
2. Given a saved link to West or B, when opened, then the result is indistinguishable from a missing record and the denial is traceable to the requester.

### User Story 2 - Change clinics deliberately (Priority P1)

A doctor working at two clinics can distinguish assignments without carrying over the previous permissions. This prevents accidental disclosure.

**Independent Test** Use one doctor assigned as manager in A and doctor in B.

**Acceptance Scenarios**

1. Given both memberships, when switching to B, then A details disappear and manager actions are unavailable.
2. Given duplicate doctor or clinic names, when selecting a workplace, then the branch and stable reference distinguish it.

### User Story 3 - Withdraw access (Priority P1)

A clinic owner needs an existing grant withdrawal to take effect even for a signed-in member. This protects patients during staff turnover.

**Independent Test** Withdraw the membership in a controlled fixture while two sessions are open.

**Acceptance Scenarios**

1. Given a committed withdrawal, when either session next requests the roster, then neither receives private information.
2. Given a suspended clinic, when any member opens its private roster, then access is denied and other active memberships still work.

3. Given a previously valid page, when a role expires or changes, then a lost grant yields the missing-record response and an otherwise authorised but outdated page requires a restart.
4. Given an unlinked, conflicting or withdrawn identity, when either directory is requested, then no assignment is disclosed even to a legacy administrator.

### Edge Cases

Missing context, an expired session, unassigned staff, a reused workplace name, a hidden branch or an unavailable authority must never select a default clinic. Public directory entries grant no private access.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** List only active workplaces and permitted branches with unique stable references and bilingual labels (stories 1 and 2).
- **FR-002** Allow discovery of the verified individual’s own active assignments before selection. Require an explicit clinic and branch for the roster and check the actor, membership, branch, permission and resource owner on every roster request and page (1 and 2).
- **FR-003** Isolate simultaneous sessions and successive workplace selections. Never combine rights across workplaces (2).
- **FR-004** Honour suspension and revocation on the next access after withdrawal commits, without waiting for sign-out (3).
- **FR-005** Record actor, time, decision, reason and correlation reference without patient details, for grants, withdrawals and both private reads including denials (1–3).
- **FR-006** Return no private data when authority or required audit recording is unavailable (1–3).
- **FR-007** Require a live named staff session linked by review to one active user and that user's corresponding live session. Deny shared, missing, ambiguous or stale credentials. Legacy roles confer no workplace rights (1–3).
- **FR-008** Reject outdated page continuations after effective access changes, including removal and restoration between reads. Recheck current rights before indicating a page conflict (2–3).

### Key Entities

A reviewed identity link connects a named staff account to one user. Sessions belong to that user. A user holds independent memberships. A clinic owns branches. A grant names a role and its permitted scope. A decision record explains access without disclosing roster contents.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Zero unauthorised rows or revealing counts across 100 alternating East, West and B requests including two concurrent sessions.
- **SC-002** Every first request after 20 independent withdrawals is denied in both sessions.
- **SC-003** At least 95 of 100 authorised workplace reads complete within 300 ms in a ten-clinic rehearsal. Reviewers can reconstruct every allow and deny decision while audit is available.
- **SC-004** Two bilingual clinic representatives can independently identify all permitted workplaces in a sample with duplicate names and explain why the other branch is inaccessible.

## Assumptions

Use fictional data and provisioned identities only. The pilot validates a private directory read and withdrawn grants. Sign-in redesign, grant administration screens, public search, patient records, booking, AI, live migration and deployment are separate features. Existing self-registration remains independent of workplace access.
