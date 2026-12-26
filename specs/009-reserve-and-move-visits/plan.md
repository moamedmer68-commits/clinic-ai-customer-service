# Implementation Plan: Reserve, move and cancel visits

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Commit, replay, cancel and move through the same authority. Use one transaction with global buffered exclusion. Programme phase 6 · APT-02 · P0.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 003, 004, 006, 008. 010 owns review screens, 012 attendance and 016 deposits. Cross-clinic rebooking requires independent actions. Held and pending payment never justify a success message.
- **Entry evidence** · Owner signed timezone, duration, closure and fee policies.
- **Surfaces** · B01, B02, B03, B04, B05, B06
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T03, T05, T06, T07, T10 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · Exactly one winner in 100 concurrent claims, no lost originals in 100 failed moves, one receipt per valid retry and 95% of commands within 750 ms. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D03, D04, D05 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `toolkit/appointment_store.py`, `toolkit/toolkits.py`, `main.py`. Proposed phase locations include `clinic_platform/booking/service.py`, `clinic_platform/scheduling/rules.py`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Authorise and claim the scoped replay key. Lock doctors, slots then appointments in UUID order, then grants, quote and pending action. Recheck database wall clock after waits. Expire local stale holds with history. For foreign claims use privileged cleanup or fail 503. Recheck schedule, authority and quote. Commit visit, history, audit, receipt and outbox together. Never call vendors under lock.

**Proposed evidence** · Race desk and patient, then inject failure between retiring original and creating successor. Revoke a grant under lock, change price and expire at the boundary. Lose a committed response and replay the same and changed selections.

**Stop or rollback** · Mapping or overlap → halt new writes, reconcile journal, never resume stale CSV. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Command evidence

The stable receipt binds appointment ID, version, status, public reference, clinic, branch, doctor, time, fee snapshot and permitted actions. Require slot and price revisions, currency, amount and policy version even when the expected fee is zero. A replay after cancellation shows current status alongside the original reference. Lookup is not possible using a public reference alone. Protect the first committed effect even if the client disconnects. Test the p99 write target of 1.5 seconds separately.

Review against [api design](../../docs/master/API_DESIGN.md) · [database design](../../docs/master/DATABASE_DESIGN.md).
