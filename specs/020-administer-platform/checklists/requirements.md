# Specification Quality Checklist · 020 · Administer the platform

Created 2026-12-26 for the [specification](../spec.md). Check the requirements before technical planning.

## Content Quality

- [x] Outcomes are stated without framework choices.
- [x] Value follows ADM-01.
- [x] The actor and result are described in everyday language.
- [x] Scenarios, requirements, entities, outcomes and assumptions are present.

## Requirement Completeness

- [x] No unresolved specification markers. Approval gates are listed separately.
- [x] FR-001 through FR-003 map directly to independent scenarios.
- [x] Quantified outcome — Every sensitive decision in 20 trials has a distinct reviewer, reason and traceable revision, with zero patient details in ordinary platform views and zero permanent support grants.
- [x] Success can be assessed independently of the chosen technology.
- [x] Each story gives initial conditions, an action and an observable result.
- [x] Boundary case — a support operator viewing alerts and an assigned case.
- [x] Scope is bounded. Metric contracts from phases 9–11 may use fixtures. 021 owns aggregate calculations and moderation. No dependency on active AI or live billing to operate the early safety controls.
- [x] Dependencies identified — 006, 013, 024.

## Feature Readiness

- [x] Check the remaining rules in each applicable scenario and repeat with lost authority for the last requirement.
- [x] Primary flow — they attempt approval and another authorised reviewer then decides.
- [x] Reviewer comparison and outcome measures define the acceptance bar.
- [x] Transport and storage choices are reserved for design.

## Notes

Design input reviewed. D01, D02, D04, D05, D07, D08 still need the decisions applicable to this feature. These marks do not attest to implementation or passing runtime tests.
