# Phase 0 research · 006 · Verify the clinic directory

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Treat applications as draft clinics with independently reviewed evidence.

**Rationale** · One professional identity can belong to several practices.

**Alternative considered** · Duplicating the doctor per clinic defeats scheduling protection.

## Dependency and evidence review

004 owns invite effects and 008 owns publication of time. Directory approval alone cannot create capacity. The phase requires the following evidence before delivery. Credential reviewer and publication criteria assigned.

| Programme evidence | Why it matters |
| --- | --- |
| ORG-01 | Same-name identities distinct, unpublished records excluded, second reviewer decides |
| ORG-02 | Only active associated doctor services and reviewed effective prices visible |

**Validation that could overturn the choice** · Attempt self-review, replace a branch after review, preview identical names and expire one licence while cached. Verify affected bookings enter staffed follow-up. Test X31 quarantine and X32 against a second active clinic. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D01, D02, D03, D04, D05 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
