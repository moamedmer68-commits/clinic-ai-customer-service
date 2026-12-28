# Feature 002 session handoff

2026-12-28 · `feature/002-migrate-legacy-stores` · Isolated worktree `.worktrees/002`

## Implementation status

**40 / 41 tasks complete (97.6%)** — all automated implementation, schema migrations, backup/restore, privacy gate, writer fencing, compatibility regressions, deterministic rehearsals, and operational documentation are complete and verified on disposable PostgreSQL 16. **1 / 41 task (T040 — SC-003)** remains explicitly **OPEN** for actual execution and sign-off by two independent authorised human reviewers.

### Commit history on `feature/002-migrate-legacy-stores`

| Commit | Summary |
| --- | --- |
| `fca986c` | Task breakdown (`tasks.md`) |
| `de71962` | Synthetic fixture definitions (`rehearsal_cases.json`) and initial setup guide (T004, T005) |
| `48dabce` | Align fixture assigned patient numbers with 8-digit legacy account format |
| `60a9784` | Analysis evidence and initial handoff |
| `cd759d0` | Fenced synthetic reference snapshots, source inventory and PostgreSQL 16 harness (T002, T003, T008) |
| `182ae1d` | Entry record, rehearsal Alembic revision `002_rehearsal`, schema, manifest and audit evidence (T001, T006–T012) |
| `aa2ecee` | Single-writer fence revision `003_writer_fence`, `writer.py`, and handover tests (T030, T036) |
| `3efebe6` | Read-only CSV/SQLite/legacy Postgres readers, validation, projections, resumable batch import and reconciliation (T014, T016–T024, T026) |
| `f28b0d8` | Protected dry-run preview, bilingual AR/EN CLI with safe correlation, import & preview suites (T013, T015, T025, T027, T028) |
| `079673d` | Authenticated backup, dual fenced restore, before-first-write rollback and after-first-write freeze + repair-forward (T029, T032, T037) |
| `950de8d` | Privacy gate revision `004_privacy_restore` (single linear head), `privacy.py` (tombstones, withdrawals, consents, legal holds, context quarantine, intent reconciliation) and restore privacy tests (T031, T033–T035) |
| `23dd6f3` | Legacy compatibility, ambiguous reference rejection, guarded write and flag-off isolation tests (T038) |
| *(head docs commit)* | Deterministic rehearsal evidence (`evidence.md`), reviewer walkthrough (`review.md`), `deployment/rehearsal/README.md`, `tasks.md` and `SESSION_HANDOFF.md` (T039, T040 prep, T041) |

## Verified test and rehearsal results

All verification ran strictly offline inside Docker (`caredesk-001-test-runner`, Python 3.12.16, `PYTHON_DOTENV_DISABLED=1`) against isolated PostgreSQL 16 containers with zero secrets or runtime data in Git.

| Check | Result |
| --- | --- |
| Feature 002 PostgreSQL 16 suite (`tests/migrate_legacy_stores`) | **29 passed, 0 failed, 0 skipped** in 28.16 s (`caredesk-002-pg`, single Alembic head `004_privacy_restore`, forced RLS verified on all 12 scoped/privacy tables, upgrade/downgrade/re-upgrade preserves legacy tables) |
| Inherited Feature 001 tenancy suite (`tests/tenancy`) | **38 passed, 0 failed, 0 skipped** in 68.88 s (`caredesk-001-pg`, sequential run, read-only mount of 001 bootstrap credential) |
| Targeted legacy store regressions (`tests/test_transactional_appointments.py`, `tests/test_shared_stores_postgres.py`) | **8 passed, 0 failed, 0 skipped** in 2.23 s (SQLite variants; prior entry run on `caredesk_ci` passed 7 PostgreSQL variants in 1.82 s) |
| Full non-PG backend baseline (`tests/` excluding `tenancy` & `migrate_legacy_stores`) | **202 passed, 0 failed, 0 skipped** in 38.60 s |
| Deterministic SC-001 / SC-002 rehearsals ([evidence.md](evidence.md)) | Two clean targets (`206.6 ms`, `128.2 ms`) and interrupted replay after slot stage (`416.1 ms`, changed row 3 reopened review with `review_required`, retry of original snapshot succeeded) agreed identically on `reconciliation_digest` (`0395f86d...`), every disposition (`6+2+2+1+1 = 12`), every target UUID, future occupied UTC windows, price distinction (`NULL` vs `0`), and `1` preserved `pending_review` account; zero source bytes mutated. |
| T16 / T17 / T20 synthetic slices ([evidence.md](evidence.md)) | Dual backup/restore digest matched (`6c5a1480...`, `1333.6 ms`); pre-erasure restore reapplied tombstones, staff withdrawal, legal hold and intent suppression with `pre_erasure_subject_visible = false`, `withdrawn_staff_authorized = false`, `replayable_intents = 0`, `outbound_deliveries = 0` (`861.5 ms`); before-first-write rollback returned `legacy` (`target_writes = 0`), after-first-write rollback was refused, and `freeze_and_repair_forward` preserved committed receipts idempotently with zero CSV fallback and `legacy` permanently fenced (`1151.4 ms`). |

## Exact commands to re-verify

Run from `.worktrees/002`:

```powershell
# Spec Kit discovery
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/002-migrate-legacy-stores'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
& ../../.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --json --require-spec --require-tasks --include-tasks

# Feature 002 rehearsal suite on isolated caredesk-002-pg
docker run --rm --network caredesk-002-tests `
  -v "${PWD}:/workspace" -w /workspace -e PYTHON_DOTENV_DISABLED=1 `
  caredesk-001-test-runner pytest -v -o cache_dir=/tmp/pytest_cache tests/migrate_legacy_stores

# Single Alembic head check
docker run --rm -v "${PWD}:/workspace" -w /workspace caredesk-001-test-runner `
  python -c "from alembic.script import ScriptDirectory; from alembic.config import Config; c = Config(); c.set_main_option('script_location', 'deployment/rehearsal/alembic'); s = ScriptDirectory.from_config(c); print(s.get_heads())"
```

See [deployment/rehearsal/README.md](../../deployment/rehearsal/README.md) for protected CLI preview/apply invocation, backup/restore, privacy gate, rollback/repair-forward procedures and fixture teardown.

## Implementation vs independent acceptance (open gates)

Feature 002's **automated synthetic implementation** is complete, and **no real migration is enabled**. Closing Feature 002 and advancing toward any live migration still requires the following **human and programme gates**:

1. **T040 / SC-003 (Independent human review — OPEN)**: Two independent authorised human reviewers must execute the walkthrough in [review.md](review.md) using only redacted outputs (zero foreign/private data) and record their signed results.
2. **Feature 001 independent acceptance**: Remains tracked on Feature 001.
3. **Integrated release RPO/RTO & real provider replay**: Production RPO ≤ 5 min, RTO ≤ 60 min, and external provider outbox/webhook replay are explicitly outside synthetic acceptance.
4. **Live transfer authorisation**: Requires signed data authority, Feature 006 mappings, Features 008–009 constraints, formal closure of Risk Register decisions D02/D04/D08, and a separate cutover decision. Keep `feature/002-migrate-legacy-stores` local and unmerged until review and approval.
