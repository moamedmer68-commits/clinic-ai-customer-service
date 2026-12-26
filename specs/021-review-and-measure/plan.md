# Implementation Plan: Review and measure outcomes

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Publish an eligible review and a suppressed aggregate. Separate verified feedback from aggregate read models. Programme phase 12 · ADM-02 · P2.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 012, 013, 020, 024. Metrics consume phase 9–11 contracts with disabled domains marked unavailable. 017 consumes only approved review summaries. Moderation staffing, thresholds and publication clearance require approval.
- **Entry evidence** · Named privileged reviewers and suppression threshold approved.
- **Surfaces** · D07, D08, P06, A08, A09, A14
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T11, T14, T21 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · Across 30 completed, cancelled and absent visits zero ineligible or duplicated ratings publish, no protected group is reconstructable and totals match the reconciled ledger to the minor unit. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D04, D05, D07 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `support/staff_console.html`, `security_controls.py`. Proposed phase locations include `clinic_platform/admin/reports.py`, `frontend/src/features/admin/Overview.tsx`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Check self and completed state at submission. Moderate before publication, remove unsafe text from display and recompute the public summary on withdrawal. Assign an independent case reviewer. Aggregate deduplicated status changes, settled payments less settled refunds, audited staff actions and metered cost by period. Reconcile source totals before release.

**Proposed evidence** · Submit twice, report a sensitive passage, appeal through support and compare before and after publication. Reconcile a mixed refund period. Subtract adjacent totals to test inference, try alternate date slices and compare visible cells with exports.

**Stop or rollback** · Sensitive aggregate → disable drill-down, invalidate exports, retain minimal approval console. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Report denominators

Attendance uses completed visits over completed plus no-show, with cancelled and rescheduled counted separately. Report an empty denominator as unavailable. Reconcile captured revenue less settled refunds by currency and booking authority, excluding pending payments. Staff activity counts scoped audited actions without message bodies. Growth counts first activations per period. Do not display AI cost when metering is incomplete. Test suppressed totals even after a second filter change. These metric definitions require owner review.

Review against [authorization matrix](../../docs/master/AUTHORIZATION_MATRIX.md) · [security and privacy](../../docs/master/SECURITY_AND_PRIVACY.md).
