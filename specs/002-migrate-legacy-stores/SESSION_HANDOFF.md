# Feature 002 session handoff

2026-12-28 · `feature/002-migrate-legacy-stores` · Isolated worktree `.worktrees/002`

## Work completed

- Ran `speckit-tasks` using Feature 002's existing design. Commit `fca986c` adds [41 ordered tasks](tasks.md), including 11 for US1, 4 for US2, 9 for US3 and 17 shared tasks. There are 14 parallel markers.
- Completed T004 and T005, **2/41 tasks (4.9%)**. Commit `de71962` adds the [synthetic scenario definitions](../../tests/migrate_legacy_stores/fixtures/rehearsal_cases.json), [isolated setup guide](../../deployment/rehearsal/README.md) and matching checkboxes. Commit `48dabce` adjusts fixture assigned patient numbers to the eight-digit form produced by legacy account approval. The 39 remaining tasks include every migration implementation and acceptance task.
- Ran `speckit-analyze` read-only, tightened the task descriptions and repeated prerequisite and coverage checks. The prerequisite script resolved the correct feature directory and returned research, model, contract, quickstart and tasks. The 16/16 checked specification-quality items attest to the quality of design input. `.specify/extensions.yml` is absent in this worktree.
- Created this handoff and updated the [plan's Constitution reference](plan.md#constitution-check) to version 0.2.0. The existing specification, architecture and scope remain those of the inherited design.

## Spec Kit analysis

All 7 functional requirements and 3 buildable success criteria have coverage. All 128 explicitly typed model fields have resolving `data-model.md` and `Entity.field` references in implementing tasks, across 14 model entities. The readiness evidence is a separate implementation gate.

| Requirement | Principal task IDs | Evidence planned |
| --- | --- | --- |
| FR-001 | T010, T014–T016, T019–T024 | Unique crosswalks, one visit per occupied slot, retry and checkpoint |
| FR-002 | T019, T025–T028 | Identity evidence, protected preview, unresolved occupancy fence |
| FR-003 | T029–T037 | Revocation replay, fenced recovery, sole writer |
| FR-004 | T002, T010, T014, T024, T027 | Exactly one disposition per source key |
| FR-005 | T017–T018, T021, T024 | Pending state preserved, unknown amount distinct from zero |
| FR-006 | T011, T028, T030, T036–T037 | Common signed handover window and atomic transition |
| FR-007 | T006–T009, T011–T013, T029–T038 | Scoped constrained roles, audit and negative permissions |
| SC-001 | T024, T029–T032, T037, T039 | Matching reconciliations, occupied exceptions resolved and restore proof |
| SC-002 | T010, T015, T023–T024, T030, T039 | Two fresh targets and interrupted replay |
| SC-003 | T040–T041 | Two independent reviewers, authority-safe walkthrough |

| Finding | Severity | Resolution |
| --- | --- | --- |
| A01 · Replaying on one target can conceal nondeterministic allocations across fresh databases | High | T010 and T015 require a reviewed reproducible allocation and separate clean-target comparison. |
| I01 · The 001 migration only accepts its named test database, and its workplace users cannot encode pending patient review | High | T009 uses a signed workspace projection fixture and separately guarded rehearsal Alembic environment. T017 preserves pending state in isolated evidence. |
| U01 · Entry baseline copies and final target restores need separate evidence | Medium | T003 describes independently prepared synthetic source baseline checks, while T039 records final restore and interrupted target replay. The accountable reviewers must confirm the procedure. |
| U02 · Dry-run source/target immutability and mandatory audit can be confused | Medium | T025 and T027 require the same conversion path, no source or target change and independent protected audit before disclosure. |
| I02 · The plan still labeled the ratified constitution as draft | Medium | The plan's after-design check now names Constitution 0.2.0. |

No blocking artifact inconsistency remains after these task clarifications. There are no unmapped requirements or unresolved field references. The analysis did not certify implementation readiness, performance, data integrity or acceptance.

## Draft source inventory and synthetic fixtures

The inventory is preparation for T002–T003. T004 supplies declarative fixture definitions. Source authority, signed manifests, materialized source snapshots, reviewed target constraints and timing decisions still need actual evidence.

| Source code reviewed | Proposed synthetic source and check |
| --- | --- |
| `toolkit/toolkits.py` and `deployment/import_appointment_schedule.py` | CSV schedule for Clinic A, with original header and row number. Preserve strings, `DD-MM-YYYY HH:MM`, boolean availability and an optional assigned patient number. The schedule importer and SQL constraints accept integers from 1,000,000 through 99,999,999. Check file snapshot digest and source immutability. Treat the old importer as evidence for format and behavior. It normalizes through pandas, locks the file and can load dotenv, so the rehearsal needs a separate read-only path. |
| `toolkit/appointment_store.py` | SQLite `appointment_slots` for Clinic B. Repeat the same shape on a standalone legacy PostgreSQL source in a separate fixture. Legacy key is `(doctor_name, starts_at)`, timestamps are naive, `patient_id` is nullable and specialty is required. Record approved zone and exact authority per period. Read legacy SQL using a consistent read-only snapshot. |
| `patient_accounts.py` | Generate account rows with independent legacy primary key and assigned patient number. The fixtures use eight-digit assigned numbers to mirror legacy account approval. Include an approved account with proven local ownership, a pending review, ambiguous/invalid contacts and an erased subject. Use reserved synthetic addresses and omit all secrets. Expire old sessions and resets. |
| `support/staff_auth.py`, `security_controls.py` | Generate a named assignment, withdrawn staff member and short-lived lock evidence. Verify that legacy global roles confer no workplace rights and never re-enable restored staff context automatically. |
| `support/chat_history.py`, `support/checkpointer.py`, `support/pending_actions.py`, `support/handoff.py` | Generate scoped handoff metadata, an unscoped thread, pending/uncertain intents and a tombstoned derivative. Quarantine unscoped data, expire replayable state and reconcile claims. Keep provider calls and delivery empty. |

**US1 balance fixture.** Use two invented clinics, separate branches and disjoint authority for CSV and SQLite schedule rows. Include two occupied and two open valid slots and two valid account disposition rows, yielding six imported keys. Add two unproven past attendance rows for the archive, two rejected non-blocking rows, one approved duplicate lineage alias and one intentionally excluded expired artifact. Expected totals by source key are 6 + 2 + 2 + 1 + 1. Expect four offers, two appointments and two initial import history entries for the four valid slots. One occupied record has explicitly unknown pricing and the other has an approved zero fee. Compare canonical IDs across two clean targets and a resumed third. Separately change an input after checkpoint, assert review is reopened, then repeat with the original approved snapshot to verify deterministic recovery.

**US2 preview fixture.** Use two unrelated professionals with the same display name, a different professional with proven membership at both clinics, two subjects sharing a phone, an ambiguous Cairo wall time, an invalid occupied owner and an overlapping buffered window. Preview must retain the separation, emit a minimal protected reason, block handover and leave input digests and target row counts unchanged. Resolve only policy-backed exception variants in separate fixtures.

**US3 restore fixture.** Restore a pre-erasure copy into a new fenced target. Apply an independent deletion/suppression journal, withdrawn grant and legal hold evidence. Test a stale writer, missing practice sign-off, concurrent owner selection, blocked send and pre-write rollback. After the first synthetic new write, check that repair forward retains committed history and obsolete writers stay fenced.

## Readiness and compatibility

- `1665772` is the inherited Feature 001 base. The [entry record](../001-isolate-clinic-access/entry.md) records owner approval of the 001 contracts at `a56a9c0`. Its handoff leaves T001, T027 and T035 open. The [programme roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) allows an accepted predecessor or signed contracts, with the specific entry evidence and named reviewer and rollback owner. The 001 entry evidence does not assign 002 ownership or approve 002's manifest.
- Before entering 002 implementation, record the accepted predecessor or signed projection used for this rehearsal, named migration/privacy reviewers and rollback owner, applicable D02/D04/D08 decisions, a signed synthetic inventory, two independently reconciled baseline copies, reviewed target constraints and a fenced restore environment. The [ratification record](../../docs/master/OWNER_RATIFICATION_0.2.0.md) applies the recorded D01 and D02 decisions to 001. The session instruction authorises bounded development and synthetic preparation. Remaining entry evidence is open.
- Proposed guard design: bind a dedicated PostgreSQL 16 database and explicit schema/role allocation to the rehearsal. Keep it disconnected from source writers and providers. Exercise migration-owner DDL separately from restricted import, scoped result and audit privileges. Verify no public permissions, no RLS bypass or inherited owner access, no cross-clinic keys and no carryover after pool reset. Treat the 001 workspace UUID pair and permission revision as signed fixture inputs, with no new HTTP surface or frontend backend dependency.
- No 002 migration, dry-run, PostgreSQL test suite, rollback, writer handover or independent acceptance ran in this session. The planned target migration and application code are at **0%**.

## Validation results

| Check | Observed result |
| --- | --- |
| 002 Spec Kit and fixture structure | Prerequisite discovery passed. Exact checklist and coverage validation found 41 unique sequential IDs, 10/10 spec requirement and criterion references, and 128/128 canonical model fields. Fixture validation found 12 distinct keys, 12 expected dispositions, 4 expected slots and 2 expected visit/history pairs. The eight-digit ownership references, Cairo gap and repeated-hour offsets, cross-clinic buffered conflict, recovery scope, repository ignore rule and local dependency pins were confirmed. |
| Existing backend regressions | 202 passed in 34.03 seconds on Windows using a workspace-private pytest temporary directory. Two LangGraph deprecation warnings. An earlier run using the default temporary directory could not access that path. |
| Existing shared-store and appointment PostgreSQL variants | 7 passed and 8 non-PostgreSQL variants deselected in 1.82 seconds on disposable `caredesk_ci`. The first attempt failed one case because a read-only bind prevented the legacy CSV lock sidecar. The passing run used a container-private synthetic CSV copy. |
| Inherited Feature 001 PostgreSQL | Initial run passed 37 and failed one latency criterion, with 88/100 within 300 ms and p95 514.1 ms. Sequential repeat passed all 38 in 76.36 seconds, with 100/100 within 300 ms and p95 219.7 ms. One deprecation warning. The latency sensitivity merits tracking in subsequent comparable runs. |
| 002 runtime and independent human review | Pending entry and implementation. No rollback or restore verification for 002. |

## Resume

1. Open the Feature 002 worktree, verify branch and status with `git branch --show-current` and `git status --short --branch` and inspect `git log -5 --oneline`. The task-plan commit is `fca986c` on base `1665772`, with verified preparation in `de71962` and `48dabce`.
2. Finish the named entry gates in T001–T003 before implementation. Track actual approvals separately from the draft source inventory and guard design in this handoff.
3. Run Spec Kit prerequisite discovery from this worktree. Use its own Python 3.12 environment if installed, or the existing repo environment at `../../.venv/Scripts/python.exe` while it is available.

   ```powershell
   $env:SPECIFY_FEATURE_DIRECTORY = 'specs/002-migrate-legacy-stores'
   $env:SPECIFY_FEATURE_NO_PERSIST = '1'
   & ../../.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --json --require-spec --require-tasks --include-tasks
   ```

4. Run `speckit-implement` after readiness. Generate only disposable fixture data, establish a separate isolated database and mount only test code, required inputs and synthetic credentials. Follow phase order in [tasks.md](tasks.md). Record PostgreSQL and legacy regressions, backup/restore, before- and after-cutover recovery and human evidence as distinct results. There is no 002 preview command until the rehearsal exists.
5. Real imports require signed data authority, Feature 006 mappings, Features 008–009 constraints and separate cutover approval. Keep this branch local and unmerged.
