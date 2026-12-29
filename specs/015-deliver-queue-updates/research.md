# Phase 0 research · 015 · Deliver queue updates

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Lease outbox work and order offers by explicit priority then creation.

**Rationale** · Two workers can observe the same cancellation and a provider acknowledgment can be lost.

**Alternative considered** · Blind resend risks duplicate or misdirected delivery.

## Dependency and evidence review

012 owns check-in. Optional external channels need individual consent and approval. WhatsApp is separately gated in 022. The phase requires the following evidence before delivery. Channel approval and retry budgets agreed.

| Programme evidence | Why it matters |
| --- | --- |
| MSG-01 | No duplicate offer or misdelivered notice, expired offers confer no capacity |

**Validation that could overturn the choice** · Race workers, accept at expiry, revoke after send and cancel before retry. Disconnect the live feed. Require p95 freshness within 5 seconds streaming or 15 polling, visibly stale by 20. Check credential expiry still unpublishes when notification fails. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D03, D04, D05 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
