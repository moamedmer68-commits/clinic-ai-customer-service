# Specification Quality Checklist · 006 · Verify the clinic directory

Created 2026-12-26 for the [specification](../spec.md). Check the requirements before technical planning.

## Content Quality

- [x] Outcomes are stated without framework choices.
- [x] Value follows ORG-01 and ORG-02.
- [x] The actor and result are described in everyday language.
- [x] Scenarios, requirements, entities, outcomes and assumptions are present.

## Requirement Completeness

- [x] No unresolved specification markers. Approval gates are listed separately.
- [x] FR-001 through FR-003 map directly to independent scenarios.
- [x] Quantified outcome — Across two branches, two namesakes and a shared doctor, zero pending or expired listings appear and disabling one clinic preserves every unaffected listing.
- [x] Success can be assessed independently of the chosen technology.
- [x] Each story gives initial conditions, an action and an observable result.
- [x] Boundary case — an expiring licence and booked patients.
- [x] Scope is bounded. 004 owns invite effects and 008 owns publication of time. Directory approval alone cannot create capacity.
- [x] Dependencies identified — 001, 003, 004, 005.

## Feature Readiness

- [x] Check the remaining rules in each applicable scenario and repeat with lost authority for the last requirement.
- [x] Primary flow — an independent reviewer approves only one complete file.
- [x] Reviewer comparison and outcome measures define the acceptance bar.
- [x] Transport and storage choices are reserved for design.

## Notes

Design input reviewed. D01, D02, D03, D04, D05 still need the decisions applicable to this feature. These marks do not attest to implementation or passing runtime tests.
