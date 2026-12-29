# Phase 0 research · 018 · Delegate patient access

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Distinguish the acting user from the beneficiary at every boundary.

**Rationale** · One household can share a phone or surname without sharing authority.

**Alternative considered** · Reusing an account session as proof prevents independent revocation.

## Dependency and evidence review

Favorites can ship separately after pilot. No implicit guardian, minor or adult authority. Eligible relationships and evidence reviewers remain legal and product gates. The phase requires the following evidence before delivery. Conflict and idempotency fixtures, bilingual participants scheduled.

| Programme evidence | Why it matters |
| --- | --- |
| PAT-03 | A revoked delegate can neither read nor change a visit, no implicit family access |

**Validation that could overturn the choice** · Use two unrelated people sharing a phone, independently remove a favorite and revoke a verified grant while confirmation waits. Repeat from another device, try an export, then show the beneficiary their unchanged visit. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D02, D03, D04 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
