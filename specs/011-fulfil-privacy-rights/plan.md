# Implementation Plan: Fulfil privacy rights

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Export and erase with a legal hold exception. Bind export access to an atomic one-use decision. Programme phase 7 · PAT-02 · P0.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 002, 003, 005, 007, 009. D04 must set lawful purposes, retention, review authority and region before real processing. Keep legacy export and deletion rights available during transition.
- **Entry evidence** · Conflict and idempotency fixtures, bilingual participants scheduled.
- **Surfaces** · P12, A13
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T15, T17 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · Across two tenants and one restored backup, zero erased or foreign items reappear, no expired or second downloads work and every retained item has a recorded reason. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D02, D04, D05 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `frontend/src/components/PortalView.tsx`, `support/data_lifecycle.py`. Proposed phase locations include `frontend/src/features/booking/Review.tsx`, `clinic_platform/privacy/requests.py`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Use 003 intake and step-up with scoped ME access. Build a machine-readable archive and bilingual summary asynchronously. Check purpose, current subject, live hold and expiry on every read. On erasure coordinate active visits, revoke credentials, sessions, proposals and sends, remove derivatives including search indexes and files. Permit purge only by a service executing approved rules.

**Proposed evidence** · Race two downloads and try a third after withdrawal. Put only an invoice under hold, restore a pre-deletion copy and verify the old archive, attachment and retrieval entry are denied. Release the hold and repeat the policy check.

**Stop or rollback** · Accidental repeated submit → freeze review entry, preserve lookup and support. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Hold precedence

The hold restricts only matching evidence. It does not reactivate credentials, permit staff browsing or restore reminders. Enumerate live paths, replicas, indexes, delivery queues, files, exports and backup restore paths in the erasure ledger. Report per-copy completion or restriction, owner and next review. A failed single-use stream requires verified reissue. Block production expiry schedules until D04 covers each class.

Review against [security and privacy](../../docs/master/SECURITY_AND_PRIVACY.md) · [database migration plan](../../docs/master/DATABASE_MIGRATION_PLAN.md).
