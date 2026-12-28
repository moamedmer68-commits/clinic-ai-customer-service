---
description: "Implementation and verification tasks for Feature 004"
---

# Tasks: Manage workplace grants

Source: [specification](spec.md), [plan](plan.md), [research](research.md), [data model](data-model.md), [interface contract](contracts/interface.md), and [validation guide](quickstart.md). Baseline: integration commit `796b278`. Use isolated synthetic data and default-off application wiring.

## Phase 1 · Setup

- [x] T001 Verify the integration baseline, dedicated branch, isolated worktree and Spec Kit artifact discovery. Record the verified context in `specs/004-manage-workplace-grants/SESSION_HANDOFF.md`.
- [X] T002 Record local entry evidence for the named identity mapping, verified recipient and invite policy, reversible PostgreSQL rehearsal, accountable reviewer and rollback owner in `specs/004-manage-workplace-grants/entry.md`. Track programme D02/D04 and independent acceptance separately.
- [X] T003 Freeze the invite and approval contract in `specs/004-manage-workplace-grants/contracts/workplace-grants.openapi.yml` after T002. Specify the verified existing staff identity, recipient-only preview, signed-in proof and approved decline, reauthentication after a grant, and the independent reviewer's eligibility, scope, decision expiry and fresh MFA. Treat the Feature 003 patient registration timestamp as insufficient evidence of mailbox control. Define safe errors, revision and idempotency binding, and offline proof delivery (FR-001, FR-004–FR-006, FR-008).

## Phase 2 · Foundation

- [X] T004 Write synthetic PostgreSQL 16 fixtures and a restricted-role migration test in `tests/manage_workplace_grants/conftest.py` and `tests/manage_workplace_grants/test_migrations.py`; test upgrade, downgrade and re-upgrade from the integrated identity head, forced row policies, composite scope and unchanged predecessor data.
- [X] T005 After T002, add the invitation state and approved proposal persistence in `migrations/versions/003_workplace_grants.py` and `migrations/versions/003_workplace_grants.sql`. Implement canonical `data-model.md` fields `invitations.email_digest`, `invitations.token_digest`, `invitations.role_id`, `invitations.branch_id`, `invitations.invited_by`, `invitations.expires_at`, `invitations.accepted_at` and `invitations.revoked_at`. Keep the directory/identity migration chain separate from the legacy rehearsal chain (FR-001, FR-004, FR-006, FR-008).
- [X] T006 Reuse canonical `data-model.md` fields `clinic_memberships.user_id`, `clinic_memberships.status`, `clinic_memberships.joined_at`, `clinic_memberships.ended_at`, `clinic_memberships.auth_version`, `clinic_memberships.display_name`, `clinic_memberships.public_staff_ref`, `user_roles.user_id`, `user_roles.role_id`, `user_roles.membership_id`, `user_roles.branch_id`, `user_roles.granted_by` and `user_roles.revoked_at` through scoped mutation entry points in `migrations/versions/003_workplace_grants.sql` and `clinic_platform/workplace_grants/service.py` (FR-001–FR-004, FR-007).
- [X] T007 Implement the matrix's bounded TEAM and elevated authority using live reads of canonical `data-model.md` fields `roles.code`, `roles.scope`, `roles.description`, `roles.enabled`, `roles.labels`, `permissions.code`, `permissions.scope`, `permissions.enabled`, `role_permissions.role_id`, `role_permissions.permission_id`, `role_permissions.valid_from` and `role_permissions.valid_until` in `migrations/versions/003_workplace_grants.sql`. Keep clinic, branch and platform authority separate and deny missing or unlisted permissions (FR-002, FR-004, FR-006, FR-008).
- [X] T008 Reuse the Feature 003 session/CSRF/Origin checks and canonical `data-model.md` fields `sessions.user_id`, `sessions.token_digest`, `sessions.auth_version`, `sessions.device_label`, `sessions.mfa_at`, `sessions.last_seen_at`, `sessions.expires_at` and `sessions.revoked_at` through `clinic_platform/identity/sessions.py` in `clinic_platform/workplace_grants/routes.py`. Extend `clinic_platform/tenancy/routes.py` and the existing directory projection to resolve a verified staff cookie alongside the named legacy bearer path and reject mixed credentials. Test unchanged flag-off behavior and cookie discovery in `tests/manage_workplace_grants/test_identity_compatibility.py`. Gate writes behind a default-off capability in `main.py` (FR-004, FR-006–FR-008).
- [X] T009 Reuse append-only auditing in `clinic_platform/workplace_grants/service.py` for canonical `data-model.md` fields `audit_logs.actor_id`, `audit_logs.branch_id`, `audit_logs.request_id`, `audit_logs.action`, `audit_logs.resource_type`, `audit_logs.resource_id`, `audit_logs.result` and `audit_logs.reason_code`. Persist allows with effects and denials independently of the failed transaction. Deny disclosure when audit fails and omit guessed foreign details (FR-002, FR-008).

## Phase 3 · US1 · Exact recipient accepts twice · P1

Independent test: An owner invites a receptionist to East. The exact verified recipient previews and accepts. Replay is rejected and exactly one scoped assignment exists.

- [X] T010 [P] [US1] Test exact versus different/unverified recipient, masked previews, expiry, rejection if approved by T003, sender loss, audit failure, outage and replay in `tests/manage_workplace_grants/test_invitations.py` (FR-001, FR-004, FR-005, FR-008, SC-001).
- [X] T011 [P] [US1] Test 20 paired invitation races and retry after ambiguous completion in `tests/manage_workplace_grants/test_invitation_races.py`; reconcile every surviving assignment and successful consume record (FR-001, SC-002).
- [X] T012 [US1] Implement creation, scoped preview before acceptance, expiry, atomic grant plus consume and approved terminal decline in `clinic_platform/workplace_grants/service.py` and `clinic_platform/workplace_grants/routes.py`. Lock the offer and revalidate current inviter, recipient binding and scope inside the write (FR-001, FR-004, FR-005, FR-008).
- [X] T013 [US1] Build the C05 invitation form and invitee preview and accept journey in `frontend/src/features/workplace-grants/Team.tsx` and `frontend/src/features/workplace-grants/api.ts`. Reuse Feature 005 shell, controls and feedback. Provide bilingual role, practice, branch, expiry and safe loading, error, empty and success states (FR-005, FR-008).
- [X] T014 [US1] Verify C05 and I06 invitation journeys in `frontend/shell-tests/workplace-grants-invites.spec.ts`: RTL/LTR, keyboard, safe refresh after interruption, exact destination, screen-reader status, no replay after locale switch (FR-001, FR-005, FR-008). _(Implemented in disjoint `frontend/workplace-tests/workplace-grants.spec.ts` via `playwright.workplace.config.ts` to keep Feature 005's 49-test `shell-tests` suite isolated.)_

## Phase 4 · US2 · Peer-manager and cross-branch escalation · P1

Independent test: An East manager attempts a peer-manager invite and a West write. Both are denied and audited. Elevated grants need a separate authorised reviewer.

- [X] T015 [US2] Test each applicable role, audience and branch pairing, privilege widening, direct API calls, stale revisions, self-approval, wrong reviewer and stale MFA in `tests/manage_workplace_grants/test_permission_matrix.py` (FR-002, FR-006, FR-008, SC-001, T14, T21).
- [X] T016 [US2] Implement scoped member queries and revision-checked updates, manager ceiling, and independent manager or ownership approval with fresh MFA, expiry and current authority revalidation in `clinic_platform/workplace_grants/service.py` and `clinic_platform/workplace_grants/routes.py` (FR-002, FR-006, FR-008).
- [X] T017 [US2] Present bounded team scope, member actions and approval feedback in `frontend/src/features/workplace-grants/Team.tsx` and validate hidden controls, stale view reset and server denial in `frontend/shell-tests/workplace-grants-permissions.spec.ts` (FR-002, FR-006, FR-008). _(Verified in disjoint `frontend/workplace-tests/workplace-grants.spec.ts`.)_

## Phase 5 · US3 · Final owner and workplace-only withdrawal · P2

Independent test: Protect a sole owner while withdrawing a receptionist's access in one clinic. Immediately deny the withdrawn scope and preserve the other clinic.

- [X] T018 [US3] Test concurrent final-owner changes, scoped invite revocation and membership suspension, competing changes, stale cursor/link reuse on a second replica and isolated retention of the other workplace in `tests/manage_workplace_grants/test_withdrawal.py` (FR-003, FR-007, FR-008, SC-001, SC-002, T09).
- [X] T019 [US3] Implement unused invitation revocation and bounded grant suspension or withdrawal, serialize last-owner checks, and invalidate affected authority through the existing membership/grant revision in `clinic_platform/workplace_grants/service.py` and `migrations/versions/003_workplace_grants.sql` (FR-003, FR-007).
- [X] T020 [US3] Bind registered stream, download and job handoff checkpoints to live authority in `clinic_platform/workplace_grants/service.py`, mirroring 001 cursor rechecks. Verify existing scoped reads and synthetic adapter revocation in `tests/manage_workplace_grants/test_access_handoffs.py`; keep unavailable future integrations explicitly pending (FR-007, FR-008, T09).
- [X] T021 [US3] Clear withdrawn workplace data in the I06/C05 flows in `frontend/src/features/workplace-grants/Team.tsx`; show only contracted, masked existing ADM state if its owner is available. Verify the A04 boundary and avoid a second suspension writer in `tests/manage_workplace_grants/test_platform_boundary.py` and `frontend/shell-tests/workplace-grants-withdrawal.spec.ts` (FR-003, FR-007, FR-008). _(Browser assertions verified in disjoint `frontend/workplace-tests/workplace-grants.spec.ts`.)_

## Phase 6 · Integrated evidence

- [X] T022 [P] Run restricted PostgreSQL 16 Feature 004 tests plus integrated 001–003 and baseline regressions with disjoint selections. Record migration cycle, concurrency and audit reconciliation results in `specs/004-manage-workplace-grants/evidence.md` (SC-001, SC-002, T09, T14, T21).
- [X] T023 [P] Run TypeScript validation, production build and Playwright in both languages. Check axe WCAG AA, keyboard/focus and narrow layouts. Capture classified synthetic screenshots in the ignored `frontend/test-results/` evidence directory (FR-005, FR-008).
- [ ] T024 Prepare and conduct the two-reviewer bilingual walkthrough in `specs/004-manage-workplace-grants/review.md`. Record actual independent sign-offs before completing this task (SC-003).
- [X] T025 Reconcile the delivered scope, backend and browser evidence with screenshot links, outstanding approvals, rollback and reproduction instructions in `specs/004-manage-workplace-grants/SESSION_HANDOFF.md`. Update completed tasks after verification.

## Dependencies and execution order

Setup T001–T003 precedes foundation. Write migration and story tests before their implementations. T004 precedes T005–T009. US1 establishes invitation transport and transactions. US2 and US3 use the shared foundation and can draft independent test files after the relevant contract freezes. T012 and T016–T021 touch the same authority or UI files and require coordinated edits. T010 and T011 can be drafted independently. T022 and T023 can run in parallel once all implementations are ready. T024 requires independent humans.

The minimum independently testable increment is the US1 owner-to-receptionist flow in a disposable environment. US2 and US3 remain required for the complete feature.
