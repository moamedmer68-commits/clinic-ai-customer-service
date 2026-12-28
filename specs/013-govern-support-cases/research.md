# Phase 0 research · 013 · Govern support cases

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Persist the case before dispatching a notice.

**Rationale** · A worker outage must never erase an urgent request.

**Alternative considered** · Treating a send attempt as successful contact gives false assurance.

## Dependency and evidence review

Staffing and public contacts require D05. Minimum admin controls ship before pilot. 020 extends oversight and 014 supplies optional assistant referrals. The phase requires the following evidence before delivery. Shift supervisor approves status and cash policy.

| Programme evidence | Why it matters |
| --- | --- |
| OPS-02 | Assigned owner and due time on every case, no false contact statement, revocation effective immediately |

**Validation that could overturn the choice** · Disable delivery, repeat intake and compare ticket count. Trigger deadline escalation across a closed shift. Verify patient-visible sequence, revoke support access during a file read and test case persistence failure with direct contact fallback. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D02, D04, D05 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
