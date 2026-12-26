# Phase 0 research · 022 · Connect one approved channel

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Admit one versioned connector per approval with a default-off adapter.

**Rationale** · Calendar, communications and insurance have different data audiences and failure effects.

**Alternative considered** · A shared omnipotent integration account cannot be revoked independently.

## Dependency and evidence review

Use 015 and 020 as the communications example. Require phase 11 only for financial dependencies. No vendor selected. Each connector, native client, telemedicine or voice programme needs separate approval and estimation. The phase requires the following evidence before delivery. Per-connector necessity, costs and privacy review signed.

| Programme evidence | Why it matters |
| --- | --- |
| EXT-01 | Sandbox receipt and revocation test per connector before enabling |

**Validation that could overturn the choice** · Use one sandbox fixture, resend an identical and altered event, disconnect during a paused worker and attempt a cross-clinic replay. Verify revocation in the vault, deletion receipts, field allowlist and unaffected manual workflows. Apply the selected portfolio row as an additional gate. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D04, D05, D08, D09 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
