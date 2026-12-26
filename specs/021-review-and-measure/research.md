# Phase 0 research · 021 · Review and measure outcomes

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Separate verified feedback from aggregate read models.

**Rationale** · A report must remain reproducible when a review is hidden or a refund settles.

**Alternative considered** · Live joins to private messages and raw patient rows widen exposure and double-count events.

## Dependency and evidence review

Metrics consume phase 9–11 contracts with disabled domains marked unavailable. 017 consumes only approved review summaries. Moderation staffing, thresholds and publication clearance require approval. The phase requires the following evidence before delivery. Named privileged reviewers and suppression threshold approved.

| Programme evidence | Why it matters |
| --- | --- |
| ADM-02 | Reconcile to ledger, suppress small cohorts and prevent duplicate or ineligible reviews |

**Validation that could overturn the choice** · Submit twice, report a sensitive passage, appeal through support and compare before and after publication. Reconcile a mixed refund period. Subtract adjacent totals to test inference, try alternate date slices and compare visible cells with exports. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D04, D05, D07 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
