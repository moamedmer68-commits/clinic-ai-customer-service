# Specification Quality Checklist · 012 · Run a clinic shift

Created 2026-12-26 for the [specification](../spec.md). Check the requirements before technical planning.

## Content Quality

- [x] Outcomes are stated without framework choices.
- [x] Value follows OPS-01.
- [x] The actor and result are described in everyday language.
- [x] Scenarios, requirements, entities, outcomes and assumptions are present.

## Requirement Completeness

- [x] No unresolved specification markers. Approval gates are listed separately.
- [x] FR-001 through FR-003 map directly to independent scenarios.
- [x] Quantified outcome — For 10 arrivals median check-in is at most 20 seconds, duplicate collection yields one receipt and the close has zero unexplained minor units.
- [x] Success can be assessed independently of the chosen technology.
- [x] Each story gives initial conditions, an action and an observable result.
- [x] Boundary case — a collector repeating a cash submission and a closer finding a discrepancy.
- [x] Scope is bounded. Queue estimates and automated delivery belong to 015. Cash collection precedes online settlement in 016. A doctor role alone cannot create provisional patients.
- [x] Dependencies identified — 003, 004, 005, 006, 009.

## Feature Readiness

- [x] Check the remaining rules in each applicable scenario and repeat with lost authority for the last requirement.
- [x] Primary flow — they search within the branch and record the new arrival.
- [x] Reviewer comparison and outcome measures define the acceptance bar.
- [x] Transport and storage choices are reserved for design.

## Notes

Design input reviewed. D03, D04, D05, D07 still need the decisions applicable to this feature. These marks do not attest to implementation or passing runtime tests.
