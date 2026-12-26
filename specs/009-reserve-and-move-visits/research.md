# Phase 0 research · 009 · Reserve, move and cancel visits

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Use one transaction with global buffered exclusion.

**Rationale** · Two channels can select different offerings over the same time.

**Alternative considered** · Cancelling first or trusting a per-slot cache loses the original or double-books.

## Dependency and evidence review

010 owns review screens, 012 attendance and 016 deposits. Cross-clinic rebooking requires independent actions. Held and pending payment never justify a success message. The phase requires the following evidence before delivery. Owner signed timezone, duration, closure and fee policies.

| Programme evidence | Why it matters |
| --- | --- |
| APT-02 | Exactly one winner, no lost original, identical committed receipt for valid replay even without provider |

**Validation that could overturn the choice** · Race desk and patient, then inject failure between retiring original and creating successor. Revoke a grant under lock, change price and expire at the boundary. Lose a committed response and replay the same and changed selections. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D03, D04, D05 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
