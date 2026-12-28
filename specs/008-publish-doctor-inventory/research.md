# Phase 0 research · 008 · Publish doctor inventory

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Serialize publication by global doctor UUID.

**Rationale** · One practitioner may work under separate tenant roles.

**Alternative considered** · A branch-only lock misses travel and cross-practice collisions.

## Dependency and evidence review

009 owns the final capacity decision. Quotes and schedule previews confer no reservation. Keep closure handling available without reminders or a model. The phase requires the following evidence before delivery. Owner signed timezone, duration, closure and fee policies.

| Programme evidence | Why it matters |
| --- | --- |
| APT-01 | Zero overlapping publication or commitments, affected visits assigned for resolution |

**Validation that could overturn the choice** · Race intersecting schedules, then adjacent visits with and without buffers. Preview a fold and a gap. Close with held, checked-in and started visits. Reconcile affected counts, explicit resolutions and reopened future inventory. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D03, D05 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
