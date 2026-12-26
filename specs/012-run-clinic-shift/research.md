# Phase 0 research · 012 · Run a clinic shift

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Reuse booking authority and one daily drawer.

**Rationale** · The desk must reconcile two shifts without creating a second visit or balance.

**Alternative considered** · An independent desk calendar and editable totals diverge on retries.

## Dependency and evidence review

Queue estimates and automated delivery belong to 015. Cash collection precedes online settlement in 016. A doctor role alone cannot create provisional patients. The phase requires the following evidence before delivery. Shift supervisor approves status and cash policy.

| Programme evidence | Why it matters |
| --- | --- |
| OPS-01 | 10 synthetic arrivals, median check-in ≤20 s, no duplicate receipt and balanced drawer |

**Validation that could overturn the choice** · Use two desks for one check-in, race a no-show, attempt completion as receptionist and retry a lost cash receipt. Compare interim and final close, then revoke one desk and repeat a patient search. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D03, D04, D05, D07 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
