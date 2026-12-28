# Feature Specification: Manage workplace grants

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** IAM-02 · P0 · programme phase 2. Invite and withdraw branch access.

Invite verified staff into multiple bounded roles. Revalidate recipient, authority, suspension and grants at every action.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The exact verified recipient accepts twice (Priority P1)

**Primary outcome** · Only one East assignment exists and the invitation cannot be reused.

**Why this priority** · Invite and withdraw branch access.

**Independent Test** Start with an owner inviting a receptionist to East. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given an owner inviting a receptionist to East, when the exact verified recipient accepts twice, then only one East assignment exists and the invitation cannot be reused.

### User Story 2 - They try to invite another manager or add West (Priority P1)

**Recovery and competing actions** · Neither change takes effect and the attempt is recorded.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a manager restricted to East. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a manager restricted to East, when they try to invite another manager or add West, then neither change takes effect and the attempt is recorded.

### User Story 3 - The owner tries to leave and withdraws the receptionist here (Priority P2)

**Authority and failure boundary** · Ownership stays covered and only the withdrawn workplace disappears on next access.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with a sole owner and an active receptionist in two clinics. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given a sole owner and an active receptionist in two clinics, when the owner tries to leave and withdraws the receptionist here, then ownership stays covered and only the withdrawn workplace disappears on next access.

### Edge Cases

- A sole owner and an active receptionist in two clinics. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that only one East assignment exists and the invitation cannot be reused (story 1).
- **FR-002** Ensure that neither change takes effect and the attempt is recorded (story 2).
- **FR-003** Ensure that ownership stays covered and only the withdrawn workplace disappears on next access (story 3).
- **FR-004** Check the sender again at acceptance.
- **FR-005** Show role, practice, branch and expiry before acceptance.
- **FR-006** Require independent approval for ownership transfer and manager grants.
- **FR-007** Suspend open access on withdrawal including exports and live updates.
- **FR-008** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Approved local invitation policy

An invitation binds an existing verified staff account to a clinic and explicit branch for each branch role. The clinic-wide ownership transfer explicitly names its clinic and requires independent approval. The signed-in recipient must present the private proof and retain the verified identity binding at acceptance. The invitation expires after 24 hours, can be declined or revoked before acceptance, and can be consumed once. Reject duplicate matching active invites. Resend invalidates the previous proof atomically. Record lifecycle decisions without storing proof or raw address in the audit log. See the [local decision](entry.md) for synthetic identity and delivery rules and separate release requirements.

### Key Entities

An invitation binds verified recipient and scope. Membership joins a person to a clinic. Each role has its own branch limits and revision.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Reject reused invite, privilege widening and final owner removal.
- **SC-002** Across 20 invitation races exactly one matching grant per valid invite survives, with zero orphaned clinics or successful cross-branch escalations.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 001, 003. No credential verification for a clinic or doctor here. 006 owns publication. A grant never confers automatic patient history access.

[risk register](../../docs/master/RISK_REGISTER.md) · D02, D04 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
