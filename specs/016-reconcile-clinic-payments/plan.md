# Implementation Plan: Reconcile clinic payments

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Reconcile one capture, failure and partial refund. Reconcile verified provider receipts independently from booking state. Programme phase 11 · FIN-01 · P2.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 009, 010, 011, 012, 013, 024. 012 owns cash and 009 owns capacity. 019 consumes payment verification for subscriptions. Merchant, accounting, tax and refund terms are unsigned D07 decisions.
- **Entry evidence** · Provider sandbox and accountant-approved journal rules.
- **Surfaces** · P14, P15, F01, F02, F03, A06
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T11, T19 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · For 100 duplicated and reordered payment events, zero duplicate credits or over-refunds and zero unexplained minor units at daily settlement. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D03, D04, D05, D07 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `support/staff_routes.py`, `frontend/src/api.ts`. Proposed phase locations include `clinic_platform/billing/ledger.py`, `frontend/src/features/finance/Close.tsx`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Verify callback source, signature through provider SDK, environment, timestamp, event ID, currency and amount before acceptance. Persist inbox evidence, reject mismatched duplicates and reconcile uncertain status externally. Reacquire 009 locks before invoice locks. Confirm only with active hold, accepted terms and current authority. Otherwise record the charge and initiate staffed compensation. Dispatch approved refunds outside the lock.

**Proposed evidence** · Replay failed, valid and late callbacks, change a duplicate amount, race partial refunds and close a drawer with cash and electronic entries. Compare provider statements, invoices, refunds, charges and receipts separately. Pause checkout on any unexplained difference.

**Stop or rollback** · Provider mismatch → pause checkout and changes, keep reconciliation and refunds staffed. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Compensation example

For a capture of 10,000 minor units, 3,000 settled and 2,000 reserved leave 5,000 available. Refuse a competing 5,001 request under the payment lock. Preserve failed attempts. On a confirmed provider failure release the reservation under the same reference. On timeout keep it reserved and reconcile. Only an independent eligible owner, scoped manager or accountant with fresh MFA can approve a refund.

Review against [api design](../../docs/master/API_DESIGN.md) · [business model](../../docs/master/BUSINESS_MODEL.md).
