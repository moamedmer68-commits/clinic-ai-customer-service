# Phase 0 research · 016 · Reconcile clinic payments

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Reconcile verified provider receipts independently from booking state.

**Rationale** · An external capture can survive a local hold expiry.

**Alternative considered** · Trusting redirect success can issue a false visit and dropping a late capture loses money.

## Dependency and evidence review

012 owns cash and 009 owns capacity. 019 consumes payment verification for subscriptions. Merchant, accounting, tax and refund terms are unsigned D07 decisions. The phase requires the following evidence before delivery. Provider sandbox and accountant-approved journal rules.

| Programme evidence | Why it matters |
| --- | --- |
| FIN-01 | No duplicate credit, unexplained variance or unreviewed late capture |

**Validation that could overturn the choice** · Replay failed, valid and late callbacks, change a duplicate amount, race partial refunds and close a drawer with cash and electronic entries. Compare provider statements, invoices, refunds, charges and receipts separately. Pause checkout on any unexplained difference. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D03, D04, D05, D07 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
