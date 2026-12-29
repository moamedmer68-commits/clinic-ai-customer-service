# Phase 0 research · 019 · Meter subscriptions

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Separate entitlement checks from access policy and settlement.

**Rationale** · A paid tier cannot grant a role and a payment outage cannot strand visits.

**Alternative considered** · Deleting excess branches on downgrade destroys existing obligations.

## Dependency and evidence review

Pilot remains a manually agreed no-charge arrangement. Rates, trial terms and merchant approval stay open under D07. Assistant usage can remain zero with AI disabled. The phase requires the following evidence before delivery. Provider sandbox and accountant-approved journal rules.

| Programme evidence | Why it matters |
| --- | --- |
| FIN-02 | One period per renewal, zero automatic visit deletion or unapproved overage |

**Validation that could overturn the choice** · Race final seats, replay a collection across the period boundary, downgrade below branch count and fail the next renewal. Verify no silent overage, no double charge and access to all booked visits before and after recovery. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D04, D07 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
