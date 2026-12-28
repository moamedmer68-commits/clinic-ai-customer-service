# Independent reviewer walkthrough · 004 · Manage workplace grants

**Criterion** SC-003 (T024) · **Branch** `feature/004-manage-workplace-grants` · **Status** **OPEN — Awaiting actual human reviewer execution**

> [!IMPORTANT]
> Do **not** pre-fill or fabricate reviewer participation, observations or sign-off. SC-003 is satisfied only when **two independent authorised human reviewers** (including a native Arabic reviewer for the bilingual `ar-EG` / `en-EG` paths) complete this walkthrough using redacted, synthetic outputs and record their signed results below.

## Review boundary and privacy rules

- Inspect only synthetic verification outputs in [evidence.md](evidence.md), the frozen contract [workplace-grants.openapi.yml](contracts/workplace-grants.openapi.yml), redacted audit rows (`audit_logs` decision codes, `request_id`, `workplace_revision`) and classified synthetic Playwright screenshots under the ignored `frontend/test-results/workplace-grants/` directory.
- Verify that zero raw invitation proofs, staff session cookies, CSRF tokens, personal email addresses or foreign clinic/branch details appear in API responses, browser storage, access logs or audit records.

## Exercise 1 — Explain exact-recipient acceptance, bounded delegation and independent approval (US1 / US2)

Review the synthetic backend and bilingual UI verification outputs in [evidence.md](evidence.md) for:
1. **Exact verified recipient & single-use acceptance (`FR-001`, `FR-004`, `FR-005`, `SC-002`)**: An owner invites a receptionist to East. Preview shows clinic, branch, role and Cairo-time expiry in both Arabic (`ar-EG`) and English (`en-EG`). A different staff member gets indistinguishable `404`; a patient session gets `401`/`403`; a revoked inviter or revoked email binding invalidates acceptance; across 20 paired concurrent acceptance races exactly one grant per invite survives (`[200, 409]`), and an `Idempotency-Key` retry after ambiguous completion reconciles safely without duplicating grants.
2. **Manager ceiling & cross-clinic isolation (`FR-002`, `FR-008`, `T14`)**: An East branch manager cannot invite a peer manager (`403`), a doctor (`403`), or to West (`404`), and an owner in Clinic A who works as a doctor in Clinic B has no manager controls in Clinic B (`403`/`404`). All denied attempts are audited independently of the rolled-back write.
3. **Independent approval for elevated grants (`FR-006`, `T21`)**: Creating a `clinic_manager` or clinic-wide `clinic_owner` invitation enters `awaiting_approval` with zero proof delivered. Self-approval (`403`), manager approval (`403`), foreign-owner approval (`404`) and stale-MFA (>15 min) approval (`403 mfa_required`) are all denied. Only a distinct same-clinic owner with fresh MFA can approve, releasing the single-use proof.

Ask each reviewer to explain in their own words (in English and Arabic where applicable):
1. Why is Feature 003 patient self-registration (`verified_at`) insufficient for staff invitations, and how does the system bind acceptance to the exact verified staff recipient and current inviter authority?
2. How does the system prevent a branch manager or a cross-clinic doctor from widening roles or touching another branch, even through direct API calls when UI controls are hidden?
3. How do `awaiting_approval`, independent fresh-MFA review and clinic-level transactional locking prevent self-approval and duplicate grants?

## Exercise 2 — Identify the safe response to Scenario 3 (US3 — sole owner & workplace-only withdrawal)

Review the Scenario 3 test path (`test_withdrawal.py`, `test_access_handoffs.py`, `test_platform_boundary.py`, `workplace-grants.spec.ts` & `evidence.md`):
1. **Final-owner protection (`FR-003`, `SC-001`)**: Two clinic owners race to remove their own `clinic_owner` grant concurrently; clinic-level locking (`FOR UPDATE`) admits exactly one (`200`) and rejects the final-owner removal (`409 conflict`), leaving `1` live clinic owner.
2. **Workplace-only suspension / withdrawal (`FR-003`, `FR-007`, `T09`)**: Suspending or revoking a dual-clinic receptionist in Clinic A immediately bumps `clinic_memberships.auth_version`, denies Clinic A roster reads (`404`) and denies queued download, stream and job checkpoints on the second PostgreSQL replica pool (`replica`), while Clinic B reads and checkpoints remain active (`200` / `allowed: true`). In the bilingual UI, refreshing access clears all prior Clinic A branch and member data.
3. **Platform boundary (`FR-008`, A04)**: A `platform`-audience session cannot read or mutate clinic grants (`401`/`403`) and no `/api/v1/admin/users` suspension writer is exposed in Feature 004.

Ask each reviewer to explain in their own words:
1. What is the safe system response when the final active owner attempts to leave or suspend their own ownership (`409 conflict` / `403 forbidden`, zero orphaned clinics), and how does an approved ownership transfer hand over ownership without leaving an uncovered gap?
2. After a receptionist is withdrawn from Clinic A, what happens to their active session, open downloads/streams/jobs on another replica, and their separate assignment in Clinic B — without exposing any other person's or foreign clinic's details?
3. What rollback step must an operator take if an ambiguous link or grant defect is discovered (`WORKPLACE_GRANTS_ENABLED=false`, preserve committed facts and audit history, reconcile before reopening)?

## Reviewer sign-off record (leave blank until actual human execution)

| Reviewer | Role / independence check | Locale verified | Date (UTC) | Exercise 1 result | Exercise 2 result | Foreign/private data exposed? | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Reviewer 1 (`TBD`) | `Pending` | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |
| Reviewer 2 (`TBD`) | `Pending` | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |

### Reviewer 1 notes

_Pending actual independent human reviewer walkthrough._

### Reviewer 2 notes

_Pending actual independent human reviewer walkthrough._
