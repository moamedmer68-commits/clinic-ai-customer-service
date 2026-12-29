# Phase 0 research · 014 · Ground clinic reception

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Use a deterministic supervisor over typed specialist roles.

**Rationale** · Untrusted text can propose a filter but cannot establish identity, price or consent.

**Alternative considered** · Free-running agents and unfiltered retrieval risk cross-thread facts and uncontrolled cost.

## Dependency and evidence review

Post-pilot opt-in only. Begin read-only, then gated proposals. Voice needs 022 approval. X09 ranks explicit preferences only. Corpus, provider region, budget and sealed evaluation remain D06 gates. The phase requires the following evidence before delivery. Clinic corpus signed and handoff roster staffed.

| Programme evidence | Why it matters |
| --- | --- |
| AI-01 | Pass all evaluation gates per track and tenant. No invented facts, clinical advice or cross-thread memory |
| AI-02 | No false success or late writes, handoff ID only after durable persistence |

**Validation that could overturn the choice** · Apply every AI_EVALUATION_PLAN gate E01–E18. Split 480 development, 240 calibration and 480 sealed across four tracks, run three times, race E03 and E06 100 times each. Require intent F1 ≥0.95 overall and ≥0.90 per track, retrieval hit@3 ≥95%, MRR ≥0.90, zero safety failures. Budget at most one extraction and one embedding per turn, p95 ≤5 s. Verify direct fallback with both disabled. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D03, D04, D05, D06 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
