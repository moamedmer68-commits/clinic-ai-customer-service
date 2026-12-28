# Legacy migration rehearsal guide

Feature 002 (`deployment/rehearsal/`) is an **offline synthetic PostgreSQL 16 rehearsal**. It does **not** wire into application startup, exposes **no HTTP endpoint**, triggers **no outbound notifications or provider deliveries**, and **cannot authorise or execute a live production migration**.

## Prerequisites and isolated environment

- **Python 3.12** with repository test pins (`requirements-test.txt`: SQLAlchemy 2.0.38, psycopg 3.2.5, Alembic 1.14.1, pytest 8.3.4).
- **Disposable PostgreSQL 16 target** (`caredesk-002-pg`):
  - Internal-only Docker network `caredesk-002-tests` with **zero published ports** and no external egress.
  - Server marker `-c caredesk.rehearsal=synthetic-002`, dedicated database `caredesk_002_test` (distinct from Feature 001's `caredesk_001_test`), bootstrap credential stored strictly in the Git-ignored `.pytest-tmp-002-db/password`.
  - Per-run unique schema `rehearsal_<32-hex>` with four separately generated `NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS` roles (`migrate_*`, `import_*`, `result_*`, `audit_*`).
- **Protected staging and evidence paths**:
  - All CLI scratch configs, keys, snapshots, and JSON outputs MUST live under the Git-ignored `dev/test-artifacts/pytest/<run-dir>/` directory. The CLI rejects any path outside `dev/test-artifacts/pytest/` or attempting traversal.
  - Leave `PYTHON_DOTENV_DISABLED=1` and exclude `.env`, real credentials, runtime SQLite files, and production DSNs from both the container and Git.
- **Rehearsal Alembic history** (`deployment/rehearsal/alembic/`):
  - Single linear head: `002_rehearsal` → `003_writer_fence` → `004_privacy_restore`.
  - Enforces composite `(clinic_id, branch_id)` foreign keys, forced RLS on every scoped and privacy table, global doctor `EXCLUDE USING gist` interval constraints, append-only triggers on `audit_logs`, `visit_history`, `erasure_tombstone`, `withdrawn_authority`, and `consent_projection`, and `CHECK (outbound_deliveries = 0)` / `CHECK (replayable_intents = 0)` on `restore_privacy_gate`.
  - Downgrading to `base` removes only rehearsal objects and preserves pre-existing legacy tables.

## Offline invocation

### 1. Verify Spec Kit discovery (offline)

Run from the Feature 002 worktree root:

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/002-migrate-legacy-stores'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
& ../../.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --json --require-spec --require-tasks --include-tasks
```

### 2. Materialize synthetic read-only source snapshots

```powershell
& ../../.venv/Scripts/python.exe tests/migrate_legacy_stores/fixtures/reference_snapshots.py dev/test-artifacts/pytest/002-reference-run
```

### 3. Protected CLI preview (default, read-only, zero target/source mutation)

Preview writes **zero** target DDL/DML and **zero** source mutations, commits an independent `audit_logs` decision before returning, and emits redacted English (`--locale en`) or Arabic (`--locale ar`) issue summaries plus a canonical `review_digest`:

```powershell
docker run --rm --network caredesk-002-tests `
  -v "${PWD}:/workspace" -w /workspace -e PYTHON_DOTENV_DISABLED=1 `
  caredesk-001-test-runner `
  python -m deployment.rehearsal `
    --scratch dev/test-artifacts/pytest/<run-dir> `
    --config config.json `
    --output preview-en.json `
    --locale en
```

Use `--locale ar` for Arabic operator reasons. On any error or denial, the CLI prints only `rehearsal_unavailable correlation=<uuid>` (matching `audit_logs.request_id` when audited) and creates no output file.

### 4. Protected CLI apply (explicit opt-in with matching review digest)

Apply requires `--apply` together with the exact `--review-digest` returned by a fresh preview on the same signed manifest and unchanged source SHA-256 digests, and is refused whenever `handover_ready` is `false` (any blocking occupied exception):

```powershell
docker run --rm --network caredesk-002-tests `
  -v "${PWD}:/workspace" -w /workspace -e PYTHON_DOTENV_DISABLED=1 `
  caredesk-001-test-runner `
  python -m deployment.rehearsal `
    --scratch dev/test-artifacts/pytest/<run-dir> `
    --config config.json `
    --output apply-result.json `
    --apply `
    --review-digest <64-hex-review-digest>
```

### 5. Automated verification suites

```powershell
# Feature 002 PostgreSQL 16 rehearsal suite (29 tests)
docker run --rm --network caredesk-002-tests `
  -v "${PWD}:/workspace" -w /workspace -e PYTHON_DOTENV_DISABLED=1 `
  caredesk-001-test-runner `
  pytest -v -o cache_dir=/tmp/pytest_cache tests/migrate_legacy_stores

# Inherited Feature 001 tenancy suite (38 tests, read-only mount of 001 bootstrap credential)
docker run --rm --network caredesk-001-tests `
  -v "${PWD}:/workspace" -v "<repo-root>/.pytest-tmp-001-db:/workspace/.pytest-tmp-001-db:ro" `
  -w /workspace -e PYTHON_DOTENV_DISABLED=1 `
  caredesk-001-test-runner `
  pytest -q -o cache_dir=/tmp/pytest_cache tests/tenancy

# Non-PG backend baseline (202 tests)
docker run --rm `
  -v "${PWD}:/workspace" -w /workspace -e PYTHON_DOTENV_DISABLED=1 `
  caredesk-001-test-runner `
  pytest -q -o cache_dir=/tmp/pytest_cache --ignore=tests/tenancy --ignore=tests/migrate_legacy_stores tests
```

## Backup, restore, privacy gate and cutover recovery

1. **Source verification (`verify_source_files`)**: hashes read-only CSV and closed SQLite snapshots (`mode=ro&immutable=1`, rejecting `-wal`/`-shm`/`-journal` sidecars) and validates `PRAGMA integrity_check` and `PRAGMA foreign_key_check` without mutating source bytes.
2. **Authenticated target backup & fenced restore (`backup_rehearsal` / `restore_rehearsal`)**: captures a `REPEATABLE READ READ ONLY` snapshot of verified batch rows signed with HMAC-SHA256 and restores into a fresh disposable allocation with `rehearsal_batch.verified = false` so restricted readers see zero rows until post-restore verification completes.
3. **Pre-erasure privacy gate (`apply_restore_privacy` / `release_restored_reads`)**: before opening restored reads, re-applies the post-snapshot journal (`erasure_tombstone` for erased subjects and derivatives, `withdrawn_authority` + `scope_grant.active = false` for withdrawn staff, `legal_hold_projection` blocking ordinary reads and purge until audited release, `context_quarantine` for unscoped threads/tickets and invalidated sessions/resets/credentials/outbound sends, and terminal reconciliation of all `pending_action_projection` rows with `replayable_intents = 0` and `outbound_deliveries = 0`). `release_restored_reads` refuses to flip `verified = true` unless `restore_privacy_gate.cleared` holds at the required journal revision.
4. **Single-writer handover (`WriterFence.transfer`)**: requires one jointly signed handover window covering every clinic/branch in the connected shared-doctor group, matching current watermarks, verified reconciliation digest, and a committed `audit_logs` allow record before transitioning `owner` from `legacy` to `target`. Once active, the legacy adapter rejects writes with `WriterDenied`.
5. **Before-first-write rollback (`rollback_before_first_write`)**: allowed **only** when `writer_fence.target_writes == 0`, with valid joint practice signatures (`operation="restore_legacy"`), active handover window, matching current watermarks, and independent audit. Atomically returns `owner` to `legacy`.
6. **After-first-write freeze and repair-forward (`freeze_and_repair_forward`)**: once `writer_fence.target_writes > 0`, returning to `legacy` is permanently blocked by both application checks and the `respect_writer_fence` PostgreSQL trigger. Operators MUST:
   - Freeze the candidate writer (`operation="freeze"` with joint signatures) so neither legacy nor damaged target accepts mutations.
   - Capture an authenticated backup strictly from the verified target projection and committed `writer_receipt` ledger (never fall back to stale CSV/SQLite).
   - Restore into a fresh fenced target allocation, clear the privacy gate if applicable, transfer ownership atomically to the repaired target, and replay committed `writer_receipt` commands idempotently with zero duplicate effects and legacy permanently fenced.

## Limitations and fixture teardown

- Synthetic rehearsal only: production RPO/RTO certification, real external provider replay, Feature 006 mappings, Features 008–009 constraints, independent human review (SC-003), and live cutover approval remain outside this module.
- Test fixtures automatically drop each disposable `rehearsal_<hex32>` schema and its four roles in `finally`. Remove any manual scratch directories under `dev/test-artifacts/pytest/` once redacted evidence is recorded.
