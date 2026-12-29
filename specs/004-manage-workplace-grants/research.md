# Phase 0 research · 004 · Manage workplace grants

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Consume invitations inside the grant transaction.

**Rationale** · A valid recipient can arrive after the inviter loses authority.

**Alternative considered** · Checking the sender only when sending permits stale grants.

## Dependency and evidence review

No credential verification for a clinic or doctor here. 006 owns publication. A grant never confers automatic patient history access. The phase requires the following evidence before delivery. Approved identity mapping and invite policy.

| Programme evidence | Why it matters |
| --- | --- |
| IAM-02 | Reject reused invite, privilege widening and final owner removal |

**Validation that could overturn the choice** · Race two acceptances and revoke the inviter between issue and first use. Try peer-manager escalation, competing owner removals and a stale member page. Verify actor, reason and revision in audit after denial. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D02, D04 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
