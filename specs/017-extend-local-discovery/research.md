# Phase 0 research · 017 · Extend local discovery

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Use ephemeral coordinates with a deterministic area fallback.

**Rationale** · A visitor can refuse proximity and still need the provider list.

**Alternative considered** · Persisting coordinates in a search URL exposes location through history.

## Dependency and evidence review

P2 even though discovery belongs to phase 5. Ratings require 021 only for that facet. 022 owns any live eligibility connector. No payer promise or automatic location request. The phase requires the following evidence before delivery. Approved sample listings and search relevance labels.

| Programme evidence | Why it matters |
| --- | --- |
| CAT-02 | Manual area works without geolocation, no personal coverage guarantee or unverified rating |

**Validation that could overturn the choice** · Deny location, revoke while loading, inspect synthetic telemetry for coordinates and compare keyboard list with map. Expire one agreement across two branches and withdraw the only eligible review. Verify the remaining filter choices. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D04, D09 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
