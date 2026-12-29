# Phase 0 research · 024 · Validate a controlled pilot

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Use bounded clinic cohorts and a signed outcome for each.

**Rationale** · Short observations and retries can inflate success rates.

**Alternative considered** · Automatic percentage promotion overlooks clinic readiness and continuity.

## Dependency and evidence review

Use synthetic scorecards until separate written pilot approval. Require at least 90% unaided completion per language before exposure. Later extensions repeat readiness and a relevant canary. Regular deployment percentages are separate. The phase requires the following evidence before delivery. Named owner, legal clearance, staffed rollback authority and explicit release permission.

| Programme evidence | Why it matters |
| --- | --- |
| PIL-01 | Each cohort meets stability and volume thresholds with explicit go decision |

**Validation that could overturn the choice** · Simulate six days with 60 confirmations, then seven days with 49, then a clean seven with 50. Require hold, hold and eligibility for review only. Compare available review conversion against the 70% target, publish raw conversion including lost slots separately and inject a false receipt to force stop. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D01, D03, D04, D05, D07, D08 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
