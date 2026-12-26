# Implementation Plan: Administer the platform

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Review one privileged decision with evidence and rollback. Compose the pilot control surfaces rather than creating a second administration authority. Programme phase 12 · ADM-01 · P2.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 006, 013, 024. Metric contracts from phases 9–11 may use fixtures. 021 owns aggregate calculations and moderation. No dependency on active AI or live billing to operate the early safety controls.
- **Entry evidence** · Named privileged reviewers and suppression threshold approved.
- **Surfaces** · A01, A02, A03, A04, A05, A06, A07, A08, A09, A10, A11, A12, A13, S01
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T14, T17, T21 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · Every sensitive decision in 20 trials has a distinct reviewer, reason and traceable revision, with zero patient details in ordinary platform views and zero permanent support grants. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D01, D02, D04, D05, D07, D08 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `support/staff_console.html`, `security_controls.py`. Proposed phase locations include `clinic_platform/admin/reports.py`, `frontend/src/features/admin/Overview.tsx`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Use a separate operator origin and step-up sessions. Route verification to 006, revocation to 003–004, rights to 011, case grants to 013 and billing to 019. Consume only redacted phase 9–11 metric contracts. Bind independent reviewer to expected revision and reason. Revert a bad change by reviewed compensating revision and invalidate caches.

**Proposed evidence** · Try replaying a signed decision against a changed target, remove a reviewer mid-export and revoke a case. Compare platform and tenant switches, restore a previous safe revision and test keyboard navigation of a redacted overview.

**Stop or rollback** · Sensitive aggregate → disable drill-down, invalidate exports, retain minimal approval console. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Operator decision record

For each protected decision bind requester, independent approver, fresh MFA evidence, revision, scope, reason, expiry and rollback reference. A super admin can see redacted settlement exceptions, never a patient ledger by default. Platform support can acknowledge alerts but cannot edit limits. Use the ORG clinic profile contract for approved owner branding. Configuration must not lift an entitlement or emergency stop. Document how a failed export is revoked.

Review against [authorization matrix](../../docs/master/AUTHORIZATION_MATRIX.md) · [user flows](../../docs/master/USER_FLOWS.md).
