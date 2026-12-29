# Rehearsal verification evidence · 002 · Reconcile legacy stores

**Branch** `feature/002-migrate-legacy-stores` · **Executed** 2026-12-28T11:58:15Z · **Classification** Synthetic rehearsal only

## Revision and environment profile

| Field | Verified value |
| --- | --- |
| Code revision (latest implementation commit before docs) | `23dd6f3` (`test(002): add legacy compatibility and flag-off isolation regressions`) |
| Rehearsal Alembic head (single linear head) | `004_privacy_restore` (`002_rehearsal` → `003_writer_fence` → `004_privacy_restore`) |
| Runtime | Python 3.12.16 (`caredesk-001-test-runner`), pytest 8.3.4, SQLAlchemy 2.0.38, psycopg 3.2.5, Alembic 1.14.1 |
| Isolated PostgreSQL 16 target | Container `caredesk-002-pg` (`postgres:16`, `-c caredesk.rehearsal=synthetic-002`, database `caredesk_002_test`, internal Docker network `caredesk-002-tests`, zero published ports) |
| Legacy PostgreSQL reference snapshot | Database `caredesk_002_legacy` via non-inheriting `rehearsal_legacy_reader` (`REPEATABLE READ READ ONLY`) |
| Inherited Feature 001 regression target | Container `caredesk-001-pg` (`postgres:16`, database `caredesk_001_test`, internal Docker network `caredesk-001-tests`, read-only credential mount) |
| Environment isolation | `PYTHON_DOTENV_DISABLED=1`, no production DSNs, no outbound network/provider credentials, per-run disposable schema `rehearsal_<hex32>` and 4 non-owner `NOSUPERUSER NOBYPASSRLS NOINHERIT` roles |

## Automated test suite counts

| Suite | Environment / profile | Passed | Failed | Skipped | Duration |
| --- | --- | ---: | ---: | ---: | ---: |
| `tests/migrate_legacy_stores` | Docker `caredesk-001-test-runner` on `caredesk-002-tests` (`caredesk-002-pg`, PostgreSQL 16) | 29 | 0 | 0 | 28.16 s |
| `tests/tenancy` | Docker `caredesk-001-test-runner` on `caredesk-001-tests` (`caredesk-001-pg`, PostgreSQL 16, sequential) | 38 | 0 | 0 | 68.88 s |
| `tests/test_transactional_appointments.py` + `tests/test_shared_stores_postgres.py` | Docker `caredesk-001-test-runner` (SQLite backend; `CAREDESK_TEST_POSTGRES_URL` unset in isolated runner) | 8 | 0 | 0 | 2.23 s |
| Full non-PG backend baseline (`tests/` excluding `tests/tenancy` and `tests/migrate_legacy_stores`) | Docker `caredesk-001-test-runner` (`PYTHON_DOTENV_DISABLED=1`) | 202 | 0 | 0 | 38.60 s |

> Note: Prior baseline PostgreSQL variants of `tests/test_transactional_appointments.py` and `tests/test_shared_stores_postgres.py` (7 passed, 8 SQLite deselected in 1.82 s on disposable `caredesk_ci`) were recorded at feature entry in [SESSION_HANDOFF.md](SESSION_HANDOFF.md); no `caredesk_ci` localhost instance was running during this isolated rehearsal pass, so only their 8 SQLite variants ran here. Zero legacy application or store modules were modified in Feature 002.

## Two clean rehearsals and interrupted replay (SC-001 / SC-002)

Executed against three fresh disposable allocations (`clean_a`, `clean_b`, `resumed_c`) on `caredesk-002-pg` using the balanced 12-key fixture from `tests/migrate_legacy_stores/fixtures/rehearsal_cases.json` (`csv-a` for `fixture-a`, `sqlite-b` for `fixture-b`).

| Check | Observed result |
| --- | --- |
| Source snapshot immutability | Verified (`source_immutable = true`); `csv-a` SHA-256 `849d99b657b462ad1af39f54206f2c75f71d915eb187994c6f22a5956da84dac`, `sqlite-b` SHA-256 `ca92aaadb12793eda43dc17674e0b093c1408d5e699dc9c892d08847f8ff3c7a` identical before and after all runs |
| Bilingual protected preview (`en` and `ar`) | `handover_ready = true`, matching `review_digest = 7cd49c228cd5c6b65acb678ad527a0fe8f329b19c50f2876356efad10cf0f62d`, zero raw source names or patient numbers disclosed |
| Clean rehearsal 1 (`clean_a`) | `206.6 ms`, `reconciliation_digest = 0395f86d22184a303f1aaff9c346b98a95291d1f8e6b906e9a0cdec7e2b8f5d1`, all scopes `matched = true` |
| Clean rehearsal 2 (`clean_b`) | `128.2 ms`, identical `reconciliation_digest`, identical target UUIDs, dispositions, counts and future occupied UTC windows |
| Interrupted replay (`resumed_c`) | Stage 1 committed (`stage = 1`, `verified = false`), restricted `result` role saw `0` slots mid-interruption; mutating row 3 (`date_slot` → `28-04-2026 09:30`) reopened review (`BatchError("review_required")`, denial audited); retrying original approved snapshot completed stages 2–3 in `416.1 ms` with identical `reconciliation_digest`, target UUIDs and occupied UTC windows |
| Cross-run equality (`clean_a == clean_b == resumed_c`) | **Exact match** on every disposition, target UUID, count, price flag and future occupied interval; **zero** unexplained occupied or ownership discrepancies |

### Reconciled scope totals

| Scope (`clinic` / `branch`) | Source keys | Imported | Archived | Rejected | Approved alias | Intentional exclusion | Accounts | Patients | Doctor assignments | Slots | Visits | Visit history | Local day (`Africa/Cairo`) | Scope digest |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `10000000-...0001` / `20000000-...0001` (`fixture-a`) | 5 | 2 | 1 | 1 | 1 | 0 | 0 | 1 | 2 | 2 | 1 | 1 | `2026-04-28: 2` | `a96a53e1de9d3afdce2f186de4e17380d52e0d7dce806b6de098b02f4167ead9` |
| `10000000-...0002` / `20000000-...0002` (`fixture-b`) | 7 | 4 | 1 | 1 | 0 | 1 | 2 | 1 | 2 | 2 | 1 | 1 | `2026-04-28: 2` | `1a481dab436f5131ac595d323c9131aebaf5266bb5b8f131cc743f0e876d79ad` |
| **Combined total** | **12** | **6** | **2** | **2** | **1** | **1** | **2** | **2** | **4** | **4** | **2** | **2** | **`2026-04-28: 4`** | **`0395f86d22184a303f1aaff9c346b98a95291d1f8e6b906e9a0cdec7e2b8f5d1`** |

- Future occupied UTC windows (shared clinician `30000000-0000-4000-8000-000000000003`, Cairo offset `+180 min`):
  - `2026-04-28T06:00:00+00:00` → `2026-04-28T06:30:00+00:00` (clinic A, `amount_minor = NULL` / unknown price preserved distinct from zero)
  - `2026-04-28T08:00:00+00:00` → `2026-04-28T08:30:00+00:00` (clinic B, `amount_minor = 0`, `currency = EGP` / known zero preserved)
- Pending review accounts preserved: `1` (`status = 'pending_review'`, `legacy_number = NULL`, non-authenticating).

## Integrated verification slices (synthetic isolation only)

| Slice | Scope exercised | Observed evidence | Timing |
| --- | --- | --- | ---: |
| **T16** (Synthetic slice) | Duplicate/same-name clinicians, Cairo DST gap (`2026-04-24T00:30:00`) and repeated hour (`2026-10-29T23:30:00`) with explicit `+02:00`/`+03:00` proof, strict integer/boolean parsing, invalid contacts, shared phone non-merging, shared-doctor buffered cross-clinic conflict, orphan occupied row blocking handover, bilingual CLI (`en`/`ar`), plus dual backup/restore (`rest_1`, `rest_2`) and Alembic downgrade/re-upgrade preserving legacy tables. | Preview kept all unproven matches separate and withheld `handover_ready = false` with `0` source/target mutations and committed independent audit. Verified target backup restored identically twice (`dual_restore_digest = 6c5a14807b2027a5e95b005fac64c2cdd15603923ab4466d72bebaee30c46f9b`, `row_disposition: 12`, `row_target: 16`, `slot_projection: 4`, `visit_projection: 2`, `visit_history: 2`) with rows fenced (`verified = false`) until explicitly released. | `1333.6 ms` (backup + dual restore) |
| **T17** (Synthetic slice) | Pre-erasure restore (`snapshot_revision = 1`) into a fresh fenced target with `rehearsal_cases.json` journal (`rev 2` patient erasure `fixture-subject-restore` + derivatives `fixture-thread`, `fixture-index-entry`; `rev 3` staff withdrawal `fixture-grant-restore`; `rev 4` legal hold `fixture-held-artifact`; `rev 5` intent suppression `fixture-in-flight-intent`), unscoped thread/ticket quarantine, expired conversation detachment, PII redaction, consent latest-decision evaluation, session/reset invalidation and disconnected outbound delivery. | Reads blocked before journal (`privacy_gate_open`). After `apply_restore_privacy` + `release_restored_reads`: `pre_erasure_subject_visible = false`, `visible_suppressed_or_held_derivatives = []`, `withdrawn_staff_authorized = false`, `replayable_intents = 0`, `outbound_deliveries = 0`, `quarantined_artifacts = 4`, `active_legal_holds = 1`, `privacy_report_digest = d66e79ebc9d5c4f01db7993282fe230777fff921e7764cbd0a0eee42ad678d50`. Legal hold blocked purge until audited release. | `861.5 ms` |
| **T20** (Synthetic slice) | Joint shared-doctor group handover (`fixture-a` + `fixture-b`), before-first-write approved rollback with current watermarks, after-first-write rollback refusal, freeze + repair-forward from verified target ledger into a fresh fenced allocation, duplicate target command replay, and fenced legacy adapter check. | Before-first-write rollback returned `owner = 'legacy'`, `target_writes = 0`. After 2 target writes, rollback to legacy was refused (`RecoveryBlocked`); `freeze_and_repair_forward` froze primary, restored from verified ledger (`backup_digest = 6c5a14807b2027a5e95b005fac64c2cdd15603923ab4466d72bebaee30c46f9b`, zero CSV fallback), replayed 2 committed commands (`replayed_commands = 2`), deduplicated a repeat of `cmd_1` (`target_writes` stayed `2`), and kept `legacy` permanently fenced (`WriterDenied`). | `1151.4 ms` |

## Explicit synthetic boundaries (out of scope for synthetic acceptance)

The following items are **NOT** certified by this synthetic rehearsal and remain open for integrated release governance:

1. **Production RPO ≤ 5 min and RTO ≤ 60 min** (T20 integrated release targets on production-sized databases, network storage, WAL archiving and live failover drills).
2. **Real external provider outbox/webhook replay and live notification delivery** (external delivery is deliberately disconnected in this offline rehearsal; `outbound_deliveries = 0` is enforced by database `CHECK` constraint).
3. **Two independent authorised human reviewer walkthroughs (SC-003 / T040)** — prepared in [review.md](review.md) and left explicitly open for real reviewer execution.
4. **Live data migration or cutover authorisation** — requires signed data authority, Feature 006 mappings, Features 008–009 constraints, closure of Risk Register decisions D02/D04/D08, and a separate cutover approval.
