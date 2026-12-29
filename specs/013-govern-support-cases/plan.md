# Implementation Plan: Govern support cases

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Acknowledge a complaint without assistant availability. Persist the case before dispatching a notice. Programme phase 8 · OPS-02 · P1.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 003, 004, 005, 006, 009. Staffing and public contacts require D05. Minimum admin controls ship before pilot. 020 extends oversight and 014 supplies optional assistant referrals.
- **Entry evidence** · Shift supervisor approves status and cash policy.
- **Surfaces** · R05, R06, R07, A01, A02, A03, A04, A10, A11, A12, A13, S01
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T09, T12, T21, T23 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · Every one of 20 cases has a deadline and owner, zero duplicated tickets or leaked internal notes and no contact claim without evidence. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D02, D04, D05 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `support/staff_console.js`, `support/handoff.py`, `support/staff_routes.py`. Proposed phase locations include `frontend/src/features/desk/Today.tsx`, `clinic_platform/operations/agenda.py`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Commit case, assignment, due time, audit and notification intent together. Propose urgent acknowledgment within 15 staffed minutes and routine within one working day. Route overdue work to the shift manager. Require a configured fallback owner or report intake unavailable. Integrate early approvals, suspensions and privacy decisions through 006, 004 and 011 rather than duplicating their writers.

**Proposed evidence** · Disable delivery, repeat intake and compare ticket count. Trigger deadline escalation across a closed shift. Verify patient-visible sequence, revoke support access during a file read and test case persistence failure with direct contact fallback.

**Stop or rollback** · Confused branches → restrict to read-only agenda, staffed downtime log and reconciled re-entry. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Handoff continuity

A platform complaint starts masked. Only a named clinic case can acquire temporary field-level access. A failed notification leaves the original queue entry visible. Store a minimal handoff summary, current assignment and due time without copying chat. Restart overdue scans from durable due times after downtime. At closure revoke grants before sending further updates. Require approved fallback contacts even when the intake service itself is unavailable.

Review against [multi tenancy](../../docs/master/MULTI_TENANCY.md) · [authorization matrix](../../docs/master/AUTHORIZATION_MATRIX.md).
