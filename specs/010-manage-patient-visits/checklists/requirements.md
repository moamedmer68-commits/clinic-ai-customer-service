# Specification Quality Checklist · 010 · Manage patient visits

Created 2026-12-26 for the [specification](../spec.md). Check the requirements before technical planning.

## Content Quality

- [x] Outcomes are stated without framework choices.
- [x] Value follows PAT-01.
- [x] The actor and result are described in everyday language.
- [x] Scenarios, requirements, entities, outcomes and assumptions are present.

## Requirement Completeness

- [x] No unresolved specification markers. Approval gates are listed separately.
- [x] FR-001 through FR-003 map directly to independent scenarios.
- [x] Quantified outcome — At least 9 of 10 participants per language complete booking unaided within three minutes, at least 90% can change and cancel and zero users see foreign history.
- [x] Success can be assessed independently of the chosen technology.
- [x] Each story gives initial conditions, an action and an observable result.
- [x] Boundary case — an account switch during review.
- [x] Scope is bounded. Self-service only in pilot. Family authority, checkout and reminders stay behind 018, 016 and 015. Support integration must pass before pilot.
- [x] Dependencies identified — 003, 005, 007, 009.

## Feature Readiness

- [x] Check the remaining rules in each applicable scenario and repeat with lost authority for the last requirement.
- [x] Primary flow — they register or sign in and resume.
- [x] Reviewer comparison and outcome measures define the acceptance bar.
- [x] Transport and storage choices are reserved for design.

## Notes

Design input reviewed. D01, D03, D04, D05 still need the decisions applicable to this feature. These marks do not attest to implementation or passing runtime tests.
