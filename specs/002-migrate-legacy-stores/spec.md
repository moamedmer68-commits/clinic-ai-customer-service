# Feature Specification: Reconcile legacy stores

**Feature Branch** `planning/complete-feature-specifications` · **Created** 2026-12-26 · **Status** Draft for approval

**Input** TEN-02 · P0 · programme phase 1. Reconcile a synthetic source and prove restore before real imports.

Adopt immutable reference keys, constrained storage and replay-safe migration with a single writer.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The same approved batch is read twice (Priority P1)

**Primary outcome** · Each input has one disposition and each valid future occupancy has one stable visit.

**Why this priority** · Reconcile a synthetic source and prove restore before real imports.

**Independent Test** Start with a migration reviewer with open and occupied rows from two stores. Use a separate fixture for this scenario.

**Acceptance Scenarios**

1. Given a migration reviewer with open and occupied rows from two stores, when the same approved batch is read twice, then each input has one disposition and each valid future occupancy has one stable visit.

### User Story 2 - An operator previews the import (Priority P1)

**Recovery and competing actions** · Unproven matches stay separate and occupied exceptions block handover.

**Why this priority** · A failure here can invalidate the primary outcome.

**Independent Test** Start with a shared phone, two same-name clinicians and an ambiguous local hour. Use a separate fixture for this scenario.

**Acceptance Scenarios**

2. Given a shared phone, two same-name clinicians and an ambiguous local hour, when an operator previews the import, then unproven matches stay separate and occupied exceptions block handover.

### User Story 3 - The new owner of writes is selected (Priority P2)

**Authority and failure boundary** · Withdrawn rights stay withdrawn and only the reconciled store can accept changes.

**Why this priority** · This checks the boundary independently before wider use.

**Independent Test** Start with a recovery lead restoring a copy made before erasure. Use a separate fixture for this scenario.

**Acceptance Scenarios**

3. Given a recovery lead restoring a copy made before erasure, when the new owner of writes is selected, then withdrawn rights stay withdrawn and only the reconciled store can accept changes.

### Edge Cases

- A recovery lead restoring a copy made before erasure. Stop if the expected protection cannot be demonstrated.
- Repeat the first action after interruption. Recheck authority and show only a verified outcome. If the result is unknown, offer a safe way to check before repeating.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Ensure that each input has one disposition and each valid future occupancy has one stable visit (story 1).
- **FR-002** Ensure that unproven matches stay separate and occupied exceptions block handover (story 2).
- **FR-003** Ensure that withdrawn rights stay withdrawn and only the reconciled store can accept changes (story 3).
- **FR-004** Classify every row as imported, archived, rejected, approved alias or intentional exclusion.
- **FR-005** Retain pending account reviews and distinguish unknown price or attendance from zero.
- **FR-006** Require every affected practice to sign the same handover window.
- **FR-007** Keep each private result within the authorised audience and purpose. Show no foreign details when access changes. Preserve a minimal decision record for sensitive actions.

### Key Entities

A batch ties a source, time range and reviewer to a crosswalk. A rejection carries a row reference, reason and resolution owner.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Two reconciliations agree, no unresolved occupied visit, restoration proven.
- **SC-002** Two clean rehearsals and one interrupted replay agree on every disposition, identifier and future occupied interval with zero residual ownership exceptions at cutover.
- **SC-003** Two independent reviewers can explain the successful outcome and identify the safe response to scenario 3 without exposing another person’s information.

## Assumptions

Dependencies · 001. Synthetic rehearsal only. A real transfer needs 006 mappings, 008–009 constraints, signed data authority and a separate cutover decision.

[risk register](../../docs/master/RISK_REGISTER.md) · D02, D04, D08 remain open. Proposed numbers are acceptance targets for review. No delivery or launch approval is implied.
