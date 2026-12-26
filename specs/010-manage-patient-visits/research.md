# Phase 0 research · 010 · Manage patient visits

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Keep a short-lived selection separate from the authenticated receipt.

**Rationale** · Login may outlast availability.

**Alternative considered** · A passive hold consumes capacity and a browser-only success page loses evidence.

## Dependency and evidence review

Self-service only in pilot. Family authority, checkout and reminders stay behind 018, 016 and 015. Support integration must pass before pilot. The phase requires the following evidence before delivery. Conflict and idempotency fixtures, bilingual participants scheduled.

| Programme evidence | Why it matters |
| --- | --- |
| PAT-01 | At least 90% unaided completion per language, verified receipt and recovery on lost response |

**Validation that could overturn the choice** · Book from a narrow Arabic page, sign in, change locale and replace the fee before acceptance. Require new review. Disconnect after commit, reload history and compare reference. Move and cancel with keyboard only and AI unavailable. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D01, D03, D04, D05 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
