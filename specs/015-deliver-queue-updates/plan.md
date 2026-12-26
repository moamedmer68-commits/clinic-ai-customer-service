# Implementation Plan: Deliver queue updates

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Offer one released slot and privately track the queue. Lease outbox work and order offers by explicit priority then creation. Programme phase 10 · MSG-01 · P2.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 009, 010, 011, 012, 013, 024. 012 owns check-in. Optional external channels need individual consent and approval. WhatsApp is separately gated in 022.
- **Entry evidence** · Channel approval and retry budgets agreed.
- **Surfaces** · P07, P08, P11, R04, R07
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T12, T18 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · Replay 100 events with zero duplicate offers or disclosed names, stop every revoked viewer and expose every exhausted attempt to authorised staff. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D03, D04, D05 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `support/handoff_notifier.py`, `support/recovery_delivery.py`. Proposed phase locations include `clinic_platform/messaging/worker.py`, `frontend/src/features/queue/Live.tsx`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Serialize eligible matching on the released slot and guard one live offer per slot. Recheck consent, verified destination, current visit, quiet hours, locale and approved template at dispatch and retry. Use the most restrictive preference. Reconcile unknown acknowledgments first. Bound retries, surface exhaustion and suppress obsolete reminders. Keep lock-screen text generic.

**Proposed evidence** · Race workers, accept at expiry, revoke after send and cancel before retry. Disconnect the live feed. Require p95 freshness within 5 seconds streaming or 15 polling, visibly stale by 20. Check credential expiry still unpublishes when notification fails.

**Stop or rollback** · Wrong recipient → pause sends and leases, keep desk list operational. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.
