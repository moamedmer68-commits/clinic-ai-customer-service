# Phase 0 research · 007 · Discover verified providers

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Read a revocable public projection.

**Rationale** · Directory speed must coexist with immediate suppression.

**Alternative considered** · Caching complete profiles without an eligibility check can advertise a suspended clinic.

## Dependency and evidence review

Run against signed schedule fixtures while 008 develops. Enable date filters only with live 008. Defer maps and insurer filters to 017 and verified rating filters to 021. Exclude sponsored rank. The phase requires the following evidence before delivery. Approved sample listings and search relevance labels.

| Programme evidence | Why it matters |
| --- | --- |
| CAT-01 | All 50 approved bilingual alias fixtures resolve within top five, clear unavailable state, no unpublished facts |

**Validation that could overturn the choice** · Test Arabic aliases and mixed digits with the same names in two branches. Compare fees with one missing, return via Back, switch locale mid-page, suspend the first result and rescan its printed code with AI unavailable. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D01, D03, D04 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
