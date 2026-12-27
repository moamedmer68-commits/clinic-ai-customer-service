# Tasks: Isolate clinic access

**Branch** `feature/001-isolate-clinic-access` · TEN-01 · Synthetic local implementation.
[Spec](spec.md) · [Plan](plan.md) · [Research](research.md) · [Model](data-model.md) · [Contract](contracts/workplaces.md) · [Proof](quickstart.md)

Apply the [ratified constitution](../../.specify/memory/constitution.md) and
[local entry record](entry.md). The approved scope is a synthetic read-only directory.
Independent reviewer assignment and acceptance remain pending.

## Format and path conventions

Paths are relative to the repository root. New paths are proposals. [P] marks only
independent work in the stated batch. Require failing tests before the respective change.
Implement only the [projected columns](data-model.md) in the disposable schema. Review deviations from the [dictionary](../../docs/master/DATABASE_DESIGN.md) at entry.

## Phase 1: Setup

- [ ] T001 Record D01 slice approval, D02 bridge, permission matrix, cursor revision and audit contract, self lookup exception to prior selection, reviewer, withdrawal fixture owner and rollback owner in `specs/001-isolate-clinic-access/entry.md`. Stop before build if unsigned. Covers FR-001–008.

  The owner signed off on the disposable local build and accepted local accountability.
  The independent reviewer assignment remains pending. See [entry.md](entry.md).
- [X] T002 [P] Verify Python 3.12 and pinned SQLAlchemy 2 and psycopg in `requirements-runtime.txt`. Isolate a reviewed Alembic pin in `requirements-test.txt` and document disposable-only tooling in `tests/tenancy/README.md` for SC-001.
- [X] T003 [P] Freeze synthetic request and response examples for both GET operations, bilingual labels, stable references, permission revisions and all error statuses in `tests/tenancy/fixtures/workplaces.json` against `specs/001-isolate-clinic-access/contracts/workplaces.md` for FR-001/002.
- [X] T004 Create an isolated PostgreSQL 16 harness in `tests/tenancy/conftest.py` with explicit disposable target allowlist, separate migration and restricted runtime roles, outbound and inherited settings blocked, two sessions with a pool of one for reuse and a separate writer connection for races. Fail instead of skipping missing controls for SC-001/002.

## Phase 2: Foundational prerequisites

- [X] T005 [P] Specify failing missing-context, forged scope, revision derivation including timed changes (FR-008), wrong branch parent, bypass privilege and connection rollback tests in `tests/tenancy/test_policy_boundary.py` for FR-002/003.
- [X] T006 [P] Specify failing allow, denied lookup after rollback and unavailable audit sink tests in `tests/tenancy/test_audit.py`. Assert no contact data or guessed foreign ID in any event for FR-005/006.
- [X] T036 [P] Specify failing shared-key, duplicate import, missing, revoked and conflicting link, mismatched digest/user, idle, version, legacy logout and global admin without grants cases in `tests/tenancy/test_principal.py` for FR-007.
- [X] T007 Model the provisioned principal projection in `clinic_platform/identity/models.py` per data-model.md → `users.id`, `users.created_at`, `users.updated_at`, `users.version`, `users.status`, `users.auth_version`, `staff_links.id`, `staff_links.created_at`, `staff_links.updated_at`, `staff_links.version`, `staff_links.legacy_staff_id`, `staff_links.user_id`, `staff_links.reviewed_by`, `staff_links.revoked_at`, `sessions.id`, `sessions.created_at`, `sessions.updated_at`, `sessions.version`, `sessions.user_id`, `sessions.token_digest`, `sessions.auth_version`, `sessions.last_seen_at`, `sessions.expires_at`, `sessions.revoked_at` for FR-002/004/007.
- [X] T008 Model the directory in `clinic_platform/tenancy/models.py` per data-model.md → `clinics.id`, `clinics.created_at`, `clinics.updated_at`, `clinics.version`, `clinics.name_ar`, `clinics.name_en`, `clinics.status`, `branches.id`, `branches.created_at`, `branches.updated_at`, `branches.version`, `branches.clinic_id`, `branches.name_ar`, `branches.name_en`, `branches.status` for FR-001/002.
- [X] T009 Add assignments to `clinic_platform/tenancy/models.py` per data-model.md → `clinic_memberships.id`, `clinic_memberships.created_at`, `clinic_memberships.updated_at`, `clinic_memberships.version`, `clinic_memberships.clinic_id`, `clinic_memberships.user_id`, `clinic_memberships.status`, `clinic_memberships.auth_version`, `clinic_memberships.display_name`, `clinic_memberships.public_staff_ref` for FR-001/004.
- [X] T010 Define effective role links in `clinic_platform/tenancy/models.py` per data-model.md → `roles.id`, `roles.created_at`, `roles.updated_at`, `roles.version`, `roles.code`, `roles.labels`, `roles.scope`, `roles.enabled`, `permissions.id`, `permissions.created_at`, `permissions.updated_at`, `permissions.version`, `permissions.code`, `permissions.scope`, `permissions.enabled`, `role_permissions.id`, `role_permissions.created_at`, `role_permissions.updated_at`, `role_permissions.version`, `role_permissions.role_id`, `role_permissions.permission_id`, `role_permissions.valid_from`, `role_permissions.valid_until`, `user_roles.id`, `user_roles.created_at`, `user_roles.updated_at`, `user_roles.version`, `user_roles.user_id`, `user_roles.role_id`, `user_roles.clinic_id`, `user_roles.membership_id`, `user_roles.branch_id`, `user_roles.granted_by`, `user_roles.revoked_at` for FR-002/003/008.
- [X] T011 Bind append-only evidence in `clinic_platform/audit/writer.py` per data-model.md → `audit_logs.id`, `audit_logs.created_at`, `audit_logs.actor_id`, `audit_logs.clinic_id`, `audit_logs.branch_id`, `audit_logs.request_id`, `audit_logs.action`, `audit_logs.resource_type`, `audit_logs.resource_id`, `audit_logs.result`, `audit_logs.reason_code`. Separate unresolved-scope security events and require durable denial recording outside aborted reads for FR-005/006.
- [X] T012 Prepare isolated metadata registration in `migrations/env.py` and reviewed additive definitions in `migrations/versions/001_workplace_directory.py`. Apply T007–011 constraints, composite scope references, live uniqueness and forced read and write policies including joins. Limit preselection to a self-only projection with verified actor and purpose. Test upgrade and recovery on empty and seeded disposable schemas. Deny owner and bypass access to runtime. Validate only on T004 fixtures for FR-002/003.
- [X] T013 Resolve a single reviewed immutable named link in `clinic_platform/identity/principal.py` via `support/staff_auth.py` identify. Implement the data-model.md credential bridge with pre-provisioned digest and account pairing, both freshness checks and T036 for FR-007. Refuse shared keys, unmapped or ambiguous users, expired sessions and revoked versions. Never convert legacy global roles to tenant grants for FR-002/004.
- [X] T014 Build transaction-local context in `clinic_platform/tenancy/policy.py`. Compute the scoped permission revision per data-model.md for FR-008. For discovery, restrict to active self assignments. For roster, intersect actor, live membership, matching branch, effective role windows and roster.read. Deny implicit wildcard, clear on success and error, and prepare T005–006 for FR-002/003/006.
- [X] T015 Seed ten fictional clinics with East and West, namesakes, suspended users, two distinct grants and a manager in A who is doctor in B in `tests/tenancy/fixtures/directory.py`. Seed reviewed links and distinct session pairs. Exercise positive and negative matrix cases including a hidden control bypass attempt, expired grants and failed evidence. Check grant audit and run T005–006 and T036 against the seed. Verify privilege separation and role isolation as the foundation exit for SC-001–004.

## Phase 3: User Story 1 — Assigned branch only (P1)

**Goal and independent test** · With the East receptionist alone, list East and inspect its roster.
A West or foreign link must be indistinguishable from a missing one. Stop on any audit gap.

- [X] T016 [P] [US1] Write failing self-list, empty list, ordering, bilingual labels and 1–50 limit tests in `tests/tenancy/test_workplaces.py` for FR-001.
- [X] T017 [P] [US1] Write failing 401, identical 404, malformed 422, unavailable 503, no-store and request correlation checks on both reads including audit after validation failures and log redaction in `tests/tenancy/test_roster.py` for FR-002/005/006.
- [X] T018 [US1] Implement self-only listing and explicit composite roster lookup in `clinic_platform/tenancy/repository.py` under the restricted role. Order both collections by contract keys, project only contract fields, deduplicate multi-role staff and omit unfiltered counts for FR-001/002.
- [X] T019 [US1] Bind opaque pagination to actor, query, scope and permission revision, including locale, session and last key per the v1 contract for FR-008 in `clinic_platform/tenancy/cursors.py`. Default to 20 rows and reject changed scope with 409 after live authorisation for FR-002/003.
- [X] T020 [US1] Compose live policy, scoped reads and required audit-before-release in `clinic_platform/tenancy/service.py`. Abort both reads safely on policy or evidence failure for FR-005/006.
- [X] T021 [US1] Expose only GET /api/v1/me/workplaces and GET /api/v1/clinics/{clinic_id}/branches/{branch_id}/roster in `clinic_platform/tenancy/routes.py`. Handle validation and denial inside this boundary before generic raw-path logging. Reject caller identity or role overrides and map safe envelopes for FR-001/002/006. Publish the typed OpenAPI diff for both operations against T003 before client integration.
- [X] T022 [US1] Register default-off routes in `main.py` using existing no-store and correlation middleware. Prove T016–017 with no graph credentials and no change to /execute authentication for FR-001/005.

## Phase 4: User Story 2 — Deliberate clinic switch (P1)

**Goal and independent test** · Use the dual-role doctor fixture alone. Enter B after A,
then alternate independent sessions. B must never inherit an A row, count or manager action.

- [X] T023 [P] [US2] Add failing dual-role, duplicate-label and stale cursor tests including tamper, cross-session, changed locale, expiry without mutation and revoke then regrant (FR-008) in `tests/tenancy/test_switch.py` for FR-001/003.
- [X] T024 [P] [US2] Add failing pool-of-one concurrency and aborted transaction probes in `tests/tenancy/test_pool.py` for SC-001.
- [X] T025 [US2] Rebuild scope from explicit selection on each page in `clinic_platform/tenancy/service.py`. Forget prior role projections and reject stale scope revisions per FR-008 even on return to A for FR-003.
- [X] T026 [US2] Verify stable ordering across pages and enforce per-branch role isolation across switches in `clinic_platform/tenancy/repository.py`. Run T023–024 over 100 alternating requests with zero leaked rows or counts for SC-001.
- [ ] T027 [US2] Record two independent bilingual representatives’ recognition of every permitted workplace and explanation of denials using duplicate names in `specs/001-isolate-clinic-access/label-review.md` for SC-004.

## Phase 5: User Story 3 — Immediate withdrawal (P1)

**Goal and independent test** · Seed a live grant and two sessions. Withdraw it in a fixture
and verify the first subsequent read fails in both while unrelated assignments still work.

- [X] T028 [P] [US3] Write failing next-request, in-flight boundary and clinic suspension, role disablement, permission window and independent membership tests with a second writer connection in `tests/tenancy/test_withdrawal.py` for FR-004.
- [X] T029 [P] [US3] Exercise missing audit, rolled-back denial and restored evidence correlation in `tests/tenancy/test_withdrawal_audit.py` for FR-005/006.
- [X] T030 [US3] Add a test-only versioned withdrawal and suspension helper with atomic change evidence in `tests/tenancy/fixtures/withdrawal.py`. Implement the locked increments, identity invalidation and change rollback in data-model.md including link withdrawal and restoration of suspended membership. Do not add a grant endpoint for FR-004/005.
- [X] T031 [US3] Recheck principal, membership and active role windows against the current primary snapshot in `clinic_platform/tenancy/policy.py`. Recompute T014's revision for FR-008 after lock waits and before evidence commit. Invalidate stale selections without waiting for logout for FR-004.
- [X] T032 [US3] Execute 20 independent withdrawals in `tests/tenancy/test_withdrawal.py`. Assert all 40 first requests fail, other scopes still work and no stale cursor exposes a row for SC-002.

## Phase 6: Polish and cross-cutting concerns

- [X] T033 [P] Measure a separate 100 authorised reads in `tests/tenancy/test_latency.py` under T004 conditions. Require at least 95 within 300 ms and reconcile all available allow/deny evidence for SC-003.
- [X] T034 [P] Prove flag-off route absence, existing patient signup and named staff compatibility in `tests/tenancy/test_compatibility.py` alongside `tests/test_staff_auth.py` and `tests/test_patient_accounts.py` for FR-002/006.
- [ ] T035 Run the [quickstart](quickstart.md) on disposable targets only. Record revision, role checks, pass/fail/skip counts, latency, reviewer evidence and router disable plus role withdrawal proof in `specs/001-isolate-clinic-access/evidence.md`. Block on any unmet SC-001–004.

  The automated rehearsal is recorded in [evidence.md](evidence.md).
  SC-004 still requires the two human reviews in [label-review.md](label-review.md).

## Dependencies and execution order

T001 → (T002 + T003) → T004 → (T005 + T006 + T036) → T007–015 → US1 → US2 → US3 → T033–035.
Test specifications can proceed in parallel within each pair. Run each red test before
its production change. US3 may exercise the US1 service with independent grants, but
serialize edits to policy and repository. Do not depend on 002, 003 or 004 delivery. T036 belongs to the initial test batch. IDs remain stable.

## Parallel examples

- US1 · T016 and T017 use distinct HTTP fixtures over the shared seed.
- US2 · T023 and T024 use separate fixture instances for cursor and pool cases.
- US3 · T028 and T029 use independent grant sets for withdrawals and audit outages.

## Implementation strategy

Demonstrate US1 privately first. Require all three stories before enabling any private
surface. Assign one editor to `main.py`, the migration chain and dependency pins.
Coordinate shared CI and root documentation with 005. Exchange only synthetic
contract examples with the UI branch. Never commit runtime evidence or credentials.
