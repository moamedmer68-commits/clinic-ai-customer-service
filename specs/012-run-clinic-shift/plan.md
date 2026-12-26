# Implementation Plan: Run a clinic shift

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Operate one branch shift including cash. Reuse booking authority and one daily drawer. Programme phase 8 · OPS-01 · P1.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 003, 004, 005, 006, 009. Queue estimates and automated delivery belong to 015. Cash collection precedes online settlement in 016. A doctor role alone cannot create provisional patients.
- **Entry evidence** · Shift supervisor approves status and cash policy.
- **Surfaces** · D01, D06, R01, R02, R03, R04, F01, F02, F03
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T03, T08, T11, T22 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · For 10 arrivals median check-in is at most 20 seconds, duplicate collection yields one receipt and the close has zero unexplained minor units. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D03, D04, D05, D07 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `support/staff_console.js`, `support/handoff.py`, `support/staff_routes.py`. Proposed phase locations include `frontend/src/features/desk/Today.tsx`, `clinic_platform/operations/agenda.py`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Filter agenda and patient searches by current branch. Allow authorised reception to create unlinked provisional patients. Use 009 for capacity, moves and cancellation. Apply expected-version transitions and issue the arrival number in the same transaction. Permit only the assigned doctor to start and complete. Record exceptional cancellation before service with reason. Staff downtime entries require reconciliation before replay.

**Proposed evidence** · Use two desks for one check-in, race a no-show, attempt completion as receptionist and retry a lost cash receipt. Compare interim and final close, then revoke one desk and repeat a patient search.

**Stop or rollback** · Confused branches → restrict to read-only agenda, staffed downtime log and reconciled re-entry. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Separation of duties

Reception can check in and collect with a branch grant but cannot start or complete service or approve a variance. A doctor may see the minimum record only for their assigned visit. The accountant sees the invoice projection only. Reprinting never posts another payment. Two captures totalling 35,000 EGP minor units and a physical count of 34,500 yield a −500 variance requiring reason and a separate approver. Never adjust captured receipts to hide it.

Review against [authorization matrix](../../docs/master/AUTHORIZATION_MATRIX.md) · [user flows](../../docs/master/USER_FLOWS.md).
