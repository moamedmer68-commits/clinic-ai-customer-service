# Implementation Plan: Verify the clinic directory

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Approve and unpublish one clinic and its assignments. Treat applications as draft clinics with independently reviewed evidence. Programme phase 4 · ORG-01, ORG-02 · P1.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 001, 003, 004, 005. 004 owns invite effects and 008 owns publication of time. Directory approval alone cannot create capacity.
- **Entry evidence** · Credential reviewer and publication criteria assigned.
- **Surfaces** · C01, C02, C03, C04, C05, C06, D02, A02, A03
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T01, T02, T13, T21 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · Across two branches, two namesakes and a shared doctor, zero pending or expired listings appear and disabling one clinic preserves every unaffected listing. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D01, D02, D03, D04, D05 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `support/staff_routes.py`, `frontend/src/api.ts`. Proposed phase locations include `clinic_platform/directory/verification.py`, `frontend/src/features/clinics/Setup.tsx`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Use ORG to collect private scanned evidence and TEAM for invitations. Require a super admin outside the practice to decide. Publish the intersection of live verification, branch, assignment, service and approved price. Invalidate cached projections synchronously on suspension, expiry or revision. Reopen only after review.

**Proposed evidence** · Attempt self-review, replace a branch after review, preview identical names and expire one licence while cached. Verify affected bookings enter staffed follow-up. Test X31 quarantine and X32 against a second active clinic.

**Stop or rollback** · Bad approval → unpublish and pause new bookings, retain existing obligations. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Publication predicate

Applicant access is limited to the draft. Verify founder evidence separately from the professional and facility. Reject a reviewer who is a member of the practice. On approval create only the reviewed founder link through 004. A new branch must not inherit a sibling’s evidence. An owner can publish an approved service only for an active assignment. A doctor can edit their own rate only under explicit delegation. Keep historical pricing unchanged.

Review against [authorization matrix](../../docs/master/AUTHORIZATION_MATRIX.md) · [database design](../../docs/master/DATABASE_DESIGN.md).
