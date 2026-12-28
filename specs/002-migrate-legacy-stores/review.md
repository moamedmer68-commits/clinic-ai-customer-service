# Independent reviewer walkthrough · 002 · Reconcile legacy stores

**Criterion** SC-003 (T040) · **Branch** `feature/002-migrate-legacy-stores` · **Status** **OPEN — Awaiting actual human reviewer execution**

> [!IMPORTANT]
> Do **not** pre-fill or fabricate reviewer participation, notes, or sign-off. SC-003 is satisfied only after **two independent authorised human reviewers** complete this walkthrough using redacted, scope-limited synthetic outputs and record their own findings below.

## Review boundary and privacy rules

- Reviewers MUST inspect only the **redacted, scope-limited outputs** produced by the offline rehearsal (`evidence.md`, CLI preview JSON in `en`/`ar`, reconciliation digests, and redacted privacy/handover reports).
- Reviewers MUST NOT inspect raw source spreadsheets, raw SQLite rows, private contact fields, credentials, or another clinic's private records.
- Confirm that zero personal names, emails, phone numbers, patient numbers, credentials, or cross-clinic records appear in any reviewed artifact.

## Exercise 1 — Explain successful deterministic reconciliation (US1 / US2)

Provide the reviewer with:
1. The redacted bilingual CLI preview outputs (`preview-en.json` and `preview-ar.json`) from a blocked fixture and from the balanced 12-key fixture.
2. The reconciled totals and digests in [evidence.md](evidence.md#two-clean-rehearsals-and-interrupted-replay-sc-001--sc-002).

Ask the reviewer to answer in their own words without consulting source files:
1. How do the disposition totals (`6 imported + 2 archived + 2 rejected + 1 approved_alias + 1 intentional_exclusion = 12`) reconcile against the generated targets (`4 slots`, `2 visits`, `2 initial history events`, `2 accounts` including `1 pending_review`)?
2. Why does the balanced total still withhold `handover_ready` when an occupied future slot is unresolved (e.g., `unproven_owner`, `ambiguous_local_time`, or `doctor_interval_overlap`), and how do both English and Arabic reason outputs guide resolution without exposing private records?
3. What proves determinism across the two clean targets and the interrupted replay, and what happened when a single row changed after the slot checkpoint?
4. How are unknown legacy prices distinguished from known zero prices (`amount_minor = NULL` vs `0 EGP`)?

## Exercise 2 — Identify the safe response to Scenario 3 (US3 / T17 / T20)

Provide the reviewer with:
1. The T17 and T20 synthetic slice evidence in [evidence.md](evidence.md#integrated-verification-slices-synthetic-isolation-only).
2. The recovery procedures in [deployment/rehearsal/README.md](../../deployment/rehearsal/README.md#backup-restore-and-cutover-recovery).

Ask the reviewer to answer in their own words:
1. When restoring a backup captured **before** an approved erasure and staff withdrawal, why must reads remain fenced until `apply_restore_privacy` clears `restore_privacy_gate`?
2. How does the reviewer verify from redacted outputs alone that erased subject derivatives (`fixture-thread`, `fixture-index-entry`), withdrawn staff (`fixture-grant-restore`), held artifacts (`fixture-held-artifact`), in-flight intents (`fixture-in-flight-intent`), and queued outbound sends cannot resurface or replay?
3. Before the first target write, what conditions are required to safely return write ownership to the legacy writer?
4. After the first target write has occurred, why is rolling back to the stale legacy CSV/SQLite writer refused, and what is the only safe recovery path (`freeze_and_repair_forward` from the verified target ledger with idempotent command replay)?

## Reviewer record (leave blank until actual human review)

| Reviewer | Role / Independence check | Date (UTC) | Exercise 1 result | Exercise 2 result | Foreign/private data exposed? | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| Reviewer 1 (`TBD`) | `Pending` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |
| Reviewer 2 (`TBD`) | `Pending` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |

### Reviewer 1 notes

_Pending actual independent human reviewer walkthrough._

### Reviewer 2 notes

_Pending actual independent human reviewer walkthrough._
