# Specification Quality Checklist · 009 · Reserve, move and cancel visits

Created 2026-12-26 for the [specification](../spec.md). Check the requirements before technical planning.

## Content Quality

- [x] Outcomes are stated without framework choices.
- [x] Value follows APT-02.
- [x] The actor and result are described in everyday language.
- [x] Scenarios, requirements, entities, outcomes and assumptions are present.

## Requirement Completeness

- [x] No unresolved specification markers. Approval gates are listed separately.
- [x] FR-001 through FR-003 map directly to independent scenarios.
- [x] Quantified outcome — Exactly one winner in 100 concurrent claims, no lost originals in 100 failed moves, one receipt per valid retry and 95% of commands within 750 ms.
- [x] Success can be assessed independently of the chosen technology.
- [x] Each story gives initial conditions, an action and an observable result.
- [x] Boundary case — an expired hold or changed cancellation terms.
- [x] Scope is bounded. 010 owns review screens, 012 attendance and 016 deposits. Cross-clinic rebooking requires independent actions. Held and pending payment never justify a success message.
- [x] Dependencies identified — 003, 004, 006, 008.

## Feature Readiness

- [x] Check the remaining rules in each applicable scenario and repeat with lost authority for the last requirement.
- [x] Primary flow — they accept once and lose the response.
- [x] Reviewer comparison and outcome measures define the acceptance bar.
- [x] Transport and storage choices are reserved for design.

## Notes

Design input reviewed. D03, D04, D05 still need the decisions applicable to this feature. These marks do not attest to implementation or passing runtime tests.
