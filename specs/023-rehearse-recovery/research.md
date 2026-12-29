# Phase 0 research · 023 · Rehearse release and recovery

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Rehearse promotion of the same signed build in synthetic staging.

**Rationale** · Rebuilding after acceptance breaks the evidence chain.

**Alternative considered** · A healthy process alone cannot prove database recovery or usable booking.

## Dependency and evidence review

Requires all pilot phases 1–8. Repeat this gate for each enabled extension. Account for every T01–T24 scenario, separating disabled portions with signed scope decisions. This is no authority to deploy. The phase requires the following evidence before delivery. Frozen release candidate and synthetic staging evidence.

| Programme evidence | Why it matters |
| --- | --- |
| REL-01 | Meet published SLOs, approved risk review, no open high release gaps |

**Validation that could overturn the choice** · Warm 10 min, sustain 45 min, spike 2× for 10 min and soak 8 h at 70% with ≥1,000 samples per class. Require p95 reads/search/slots/writes ≤300/500/350/750 ms, unexpected 5xx below 0.1% at forecast. Repeat denial and positive paths after failover. Exercise keyboard, screen readers and Arabic on constrained mobile. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D01, D02, D03, D04, D05, D06, D07, D08 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
