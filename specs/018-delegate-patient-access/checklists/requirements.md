# Specification Quality Checklist · 018 · Delegate patient access

Created 2026-12-26 for the [specification](../spec.md). Check the requirements before technical planning.

## Content Quality

- [x] Outcomes are stated without framework choices.
- [x] Value follows PAT-03.
- [x] The actor and result are described in everyday language.
- [x] Scenarios, requirements, entities, outcomes and assumptions are present.

## Requirement Completeness

- [x] No unresolved specification markers. Approval gates are listed separately.
- [x] FR-001 through FR-003 map directly to independent scenarios.
- [x] Quantified outcome — Across 20 revocation races no read or change succeeds after withdrawal and no favorite becomes visible to a delegate.
- [x] Success can be assessed independently of the chosen technology.
- [x] Each story gives initial conditions, an action and an observable result.
- [x] Boundary case — a grant withdrawn while review is open.
- [x] Scope is bounded. Favorites can ship separately after pilot. No implicit guardian, minor or adult authority. Eligible relationships and evidence reviewers remain legal and product gates.
- [x] Dependencies identified — 010, 011, 024.

## Feature Readiness

- [x] Check the remaining rules in each applicable scenario and repeat with lost authority for the last requirement.
- [x] Primary flow — they remove a saved doctor.
- [x] Reviewer comparison and outcome measures define the acceptance bar.
- [x] Transport and storage choices are reserved for design.

## Notes

Design input reviewed. D02, D03, D04 still need the decisions applicable to this feature. These marks do not attest to implementation or passing runtime tests.
