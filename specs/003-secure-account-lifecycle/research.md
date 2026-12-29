# Phase 0 research · 003 · Secure account lifecycle

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Separate audience-bound sessions with revocation checks.

**Rationale** · A phone may serve several accounts and a revoked device may reach another replica.

**Alternative considered** · A long-lived self-contained credential delays withdrawal.

## Dependency and evidence review

Direct patient signup remains independent of staff onboarding. Privacy intake links to 011 and reviewed legacy imports to 002. The phase requires the following evidence before delivery. Approved identity mapping and invite policy.

| Programme evidence | Why it matters |
| --- | --- |
| IAM-01 | Registration creates authenticated subject without staff review, used reset and revoked sessions fail |

**Validation that could overturn the choice** · Use the same phone with two accounts, replay a reset concurrently and open the old cookie on a second replica. Compare neutral replies, verify revocation, then exercise password change, factor loss and a missing delivery provider without issuing a bypass. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D02, D04 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
