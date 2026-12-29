# Implementation Plan: Publish doctor inventory

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Publish bounded schedule across two practices. Serialize publication by global doctor UUID. Programme phase 6 · APT-01 · P0.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 001, 003, 004, 006. 009 owns the final capacity decision. Quotes and schedule previews confer no reservation. Keep closure handling available without reminders or a model.
- **Entry evidence** · See [entry.md](entry.md) for the owner-authorized isolated development baseline and provisional timezone, duration, closure and fee policies. Independent acceptance and production policies remain open under the [0.3.0 amendment](../../docs/master/OWNER_RATIFICATION_0.3.0.md).
- **Surfaces** · D03, D04, D05, B01
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T02, T08, T13 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · For two practices and 60 local dates, zero conflicting cross-location offers, every closure case has an owner and 95% of slot views complete within 350 ms. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D03, D05 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `toolkit/appointment_store.py`, `toolkit/toolkits.py`, `main.py`. Proposed phase locations include `clinic_platform/booking/service.py`, `clinic_platform/scheduling/rules.py`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Expand Africa/Cairo civil dates using the timezone database. Round-trip offsets and revalidate the advancing horizon. Under the doctor lock withdraw superseded offers and publish validated replacements together. Subtract blocking appointments including those with withdrawn slots via a restricted yes/no overlap check. Mark closed before queuing outreach, never silently move a patient.

**Proposed evidence** · Race intersecting schedules, then adjacent visits with and without buffers. Preview a fold and a gap. Close with held, checked-in and started visits. Reconcile affected counts, explicit resolutions and reopened future inventory.

**Stop or rollback** · Mapping or overlap → halt new writes, reconcile journal, never resume stale CSV. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Boundary example

Split overnight hours on local dates. For a 10:00–10:30 visit with ten minutes of cleanup, another location cannot publish 10:35. A 10:40 start fits only if its own preparation and travel buffers allow it. A same-branch alternative is still removed from availability after either visit commits. A conflicting clinic receives only an unavailable interval. The owner of an affected visit handles contact through an authorised case.

Review against [database design](../../docs/master/DATABASE_DESIGN.md) · [authorization matrix](../../docs/master/AUTHORIZATION_MATRIX.md).
