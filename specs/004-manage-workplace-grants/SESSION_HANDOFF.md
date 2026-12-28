# Feature 004 session handoff

2026-12-28 · `feature/004-manage-workplace-grants` · `.worktrees/004`

## Verified baseline and progress

- The isolated feature branch starts at integration commit `796b278`, which incorporates 001, 002, 003 and 005. `main` was verified at `a231288`. The integration worktree was clean when checked.
- Spec Kit task setup and read-only analysis discovery succeeded. [Tasks](tasks.md) contains 25 numbered tasks across three stories and supporting phases. T001 is verified. The specification quality checklist has 16 of 16 items marked by its existing reviewers and has not been edited.
- The task map covers FR-001–FR-008, SC-001–SC-003 and all 49 constrained fields from the [data model](data-model.md). Source comparison included Feature 001's legacy principal and directory policies, Feature 003's account session and verification logic, and the programme authorization matrix.
- This branch currently records planning only. No Feature 004 runtime code, database revision, tests or browser screenshots have been produced. Automated evidence on predecessors remains in their original handoffs and the separate CI workstream.

## Entry evidence and interface decisions

The [plan](plan.md) requires approved identity mapping and an invite policy. [The ratification record](../../docs/master/OWNER_RATIFICATION_0.2.0.md) covers Feature 001 development. [Feature 003's entry record](../003-secure-account-lifecycle/entry.md) excludes staff invitations. The Feature 004 data model grants no migration authorization. T002 needs the local decision for verified staff identities, invite lifetime and use, elevated reviewers, accountable review/rollback and disposable migration rehearsal. Programme D02/D04 and SC-003 are separate human decisions.

| Interface gap | Resolution path |
| --- | --- |
| Existing patient registration sets `verified_at` without proving control of the address, and the identity audience is single-valued. | T002–T003 define verified existing staff recipient mapping and evidence. Preserve existing patient access and require independent recipient proof. |
| The directory currently resolves only the legacy named bearer. | T008 extends the existing `/me/workplaces` projection to valid staff sessions and verifies preservation of legacy behavior. |
| The invitation contract has no explicit recipient preview and the matrix requires independent approval without an implementation contract. | T003 defines recipient-only preview and the approved decision flow. T015–T016 verify scope, no self-approval, fresh MFA and stale decisions. |
| The inherited role model only grants `roster.read` and enforces clinic-only `user_roles`. | T005–T007 require an additive migration, matrix-bounded grants, restricted database roles and isolated platform authority. |
| The runtime lacks an ADM suspension writer and scoped live updates/downloads for this slice. | T020–T021 exercise the existing directory and fixture adapters. Keep downstream acceptance pending and preserve the A04 consumer contract. |

## Resume

1. Record the local entry decision in `entry.md` and freeze the bounded invite and independent approval contract. Keep the feature off outside the authorised synthetic cohort.
2. From `.worktrees/004`, check the active branch and status. Run the following checkout-local prerequisites, then use `$speckit-implement` in task order.

   ```powershell
   $env:SPECIFY_FEATURE_DIRECTORY = 'specs/004-manage-workplace-grants'
   $env:SPECIFY_FEATURE_NO_PERSIST = '1'
   & ../../.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --json --require-spec --require-tasks --include-tasks
   ```

3. Keep the existing Feature 001 policy projection and audit semantics. Serialize clinic grant writes and final-owner protection within the same authority and use the existing Feature 003 staff session and CSRF controls.
4. Build C05 and I06 on Feature 005's `WorkNav`, `WorkList`, `Inputs`, `Dialog`, `States` and locale provider. Present the complete destination for confirmation, restore invoking focus, recheck authority on return and measure both directions at a narrow and a wide viewport. Capture synthetic Playwright evidence for the implemented flows.
5. Run the [validation guide](quickstart.md) on isolated PostgreSQL 16, capture backend and browser evidence, and obtain the independent bilingual walkthrough. Reassess prerequisites for Feature 006 after Feature 004 acceptance.
