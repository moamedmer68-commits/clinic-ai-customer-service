# Implementation Plan: Reconcile legacy stores

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Reconcile a synthetic source and prove restore before real imports. Freeze the full shared-doctor group. Programme phase 1 · TEN-02 · P0.

## Technical Context

Offline Python 3.12 rehearsal with reviewed SQLAlchemy 2 and Alembic changes in a disposable PostgreSQL 16 environment. No live connectors.

- **Dependencies** · 001. Synthetic rehearsal only. A real transfer needs 006 mappings, 008–009 constraints, signed data authority and a separate cutover decision.
- **Entry evidence** · Two reconciled synthetic copies, signed input inventory, target constraints and a fenced restore environment.
- **Surfaces** · Offline restricted evidence only.
- **Storage and consistency** · Encrypted staging, read-only sources and an isolated target.
- **Verification** · T16, T17, T20 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · Two clean rehearsals and one interrupted replay agree on every disposition, identifier and future occupied interval with zero residual ownership exceptions at cutover. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D02, D04, D08 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `deployment/import_appointment_schedule.py`, `toolkit/appointment_store.py` and `patient_accounts.py`. Proposed isolated tooling under `deployment/rehearsal/`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Use the source inventory and conversion matrix in DATABASE_MIGRATION_PLAN for CSV, SQLite and PostgreSQL. Stage original values with checksums in an isolated encrypted workspace. Resolve offsets and identity evidence, load parents before links and slots before occupied visits. Validate using the restricted role. Fence old writers, drain deltas and reconcile again. After the first new write repair forward, never restore a stale CSV writer.

**Proposed evidence** · Restart after the slot stage with a changed row and a repeated name. Compare both fresh restores to the signed source ledger, confirm tombstones and require an empty delivery queue. Attempt a fenced legacy write and require refusal.

**Stop or rollback** · Mismatch → keep the target fenced and reopen the exception ledger. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Source accounting

For a rehearsal of 12 keys, 6 imported + 2 archived + 2 rejected + 1 approved alias + 1 excluded must equal 12. Count generated targets separately. Even balanced totals fail if one future occupied row is rejected. Compare restored checksums and crosswalk IDs, account review state, time zone offsets and slot occupancy. Reconcile displaced handoffs with staff before enabling any writer. A successful rehearsal cannot authorise a live import.

Review against [database migration plan](../../docs/master/DATABASE_MIGRATION_PLAN.md) · [gap analysis](../../docs/master/GAP_ANALYSIS.md).
