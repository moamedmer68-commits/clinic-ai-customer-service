# Phase 0 research · 011 · Fulfil privacy rights

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Bind export access to an atomic one-use decision.

**Rationale** · A downloaded copy can outlive the original grant.

**Alternative considered** · A reusable signed link cannot enforce withdrawal on its own.

## Dependency and evidence review

D04 must set lawful purposes, retention, review authority and region before real processing. Keep legacy export and deletion rights available during transition. The phase requires the following evidence before delivery. Conflict and idempotency fixtures, bilingual participants scheduled.

| Programme evidence | Why it matters |
| --- | --- |
| PAT-02 | No foreign or previously erased content returned, active care protected |

**Validation that could overturn the choice** · Race two downloads and try a third after withdrawal. Put only an invoice under hold, restore a pre-deletion copy and verify the old archive, attachment and retrieval entry are denied. Release the hold and repeat the policy check. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D02, D04, D05 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
