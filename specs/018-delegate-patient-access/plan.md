# Implementation Plan: Delegate patient access

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Withdraw delegation before confirmation. Favorites can ship separately. Distinguish the acting user from the beneficiary at every boundary. Programme phase 7 · PAT-03 · P2.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 010, 011, 024. Favorites can ship separately after pilot. No implicit guardian, minor or adult authority. Eligible relationships and evidence reviewers remain legal and product gates.
- **Entry evidence** · Conflict and idempotency fixtures, bilingual participants scheduled.
- **Surfaces** · P04, P05
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T15 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · Across 20 revocation races no read or change succeeds after withdrawal and no favorite becomes visible to a delegate. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D02, D03, D04 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `frontend/src/components/PortalView.tsx`, `support/data_lifecycle.py`. Proposed phase locations include `frontend/src/features/booking/Review.tsx`, `clinic_platform/privacy/requests.py`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Treat ME submission as a request for verification only. Require approved evidence review under D04 before granting minimum rights. Check authority on each read and again under the 009 lock. Invalidate open reviews, cached lists and pending decisions on withdrawal. Keep favorites separately switchable.

**Proposed evidence** · Use two unrelated people sharing a phone, independently remove a favorite and revoke a verified grant while confirmation waits. Repeat from another device, try an export, then show the beneficiary their unchanged visit.

**Stop or rollback** · Accidental repeated submit → freeze review entry, preserve lookup and support. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Delegation lifecycle

An upload alone grants nothing. Use a restricted review case until the entitled reviewer, evidence class and expiry are determined. Only then materialise an approved delegation. Deny actions outside the reviewed verbs, including cancellation for a booking-only grant. A withdrawn delegate loses subsequent reads even if they originally made the reservation. The beneficiary keeps their receipt. Acting on behalf never implies shared history or chat.

Review against [authorization matrix](../../docs/master/AUTHORIZATION_MATRIX.md) · [security and privacy](../../docs/master/SECURITY_AND_PRIVACY.md).
