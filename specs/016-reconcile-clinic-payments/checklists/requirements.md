# Specification Quality Checklist · 016 · Reconcile clinic payments

Created 2026-12-26 for the [specification](../spec.md). Check the requirements before technical planning.

## Content Quality

- [x] Outcomes are stated without framework choices.
- [x] Value follows FIN-01.
- [x] The actor and result are described in everyday language.
- [x] Scenarios, requirements, entities, outcomes and assumptions are present.

## Requirement Completeness

- [x] No unresolved specification markers. Approval gates are listed separately.
- [x] FR-001 through FR-003 map directly to independent scenarios.
- [x] Quantified outcome — For 100 duplicated and reordered payment events, zero duplicate credits or over-refunds and zero unexplained minor units at daily settlement.
- [x] Success can be assessed independently of the chosen technology.
- [x] Each story gives initial conditions, an action and an observable result.
- [x] Boundary case — a partial refund followed by a larger request.
- [x] Scope is bounded. 012 owns cash and 009 owns capacity. 019 consumes payment verification for subscriptions. Merchant, accounting, tax and refund terms are unsigned D07 decisions.
- [x] Dependencies identified — 009, 010, 011, 012, 013, 024.

## Feature Readiness

- [x] Check the remaining rules in each applicable scenario and repeat with lost authority for the last requirement.
- [x] Primary flow — they return from hosted deposit checkout.
- [x] Reviewer comparison and outcome measures define the acceptance bar.
- [x] Transport and storage choices are reserved for design.

## Notes

Design input reviewed. D03, D04, D05, D07 still need the decisions applicable to this feature. These marks do not attest to implementation or passing runtime tests.
