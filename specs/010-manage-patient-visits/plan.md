# Implementation Plan: Manage patient visits

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Complete and retrieve a visit in both languages. Keep a short-lived selection separate from the authenticated receipt. Programme phase 7 · PAT-01 · P1.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 003, 005, 007, 009. Self-service only in pilot. Family authority, checkout and reminders stay behind 018, 016 and 015. Support integration must pass before pilot.
- **Entry evidence** · Conflict and idempotency fixtures, bilingual participants scheduled.
- **Surfaces** · B01, B02, B03, B04, B05, B06, P01, P02, P03, P13
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T06, T10, T13, T22 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · At least 9 of 10 participants per language complete booking unaided within three minutes, at least 90% can change and cancel and zero users see foreign history. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D01, D03, D04, D05 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `frontend/src/components/PortalView.tsx`, `support/data_lifecycle.py`. Proposed phase locations include `frontend/src/features/booking/Review.tsx`, `clinic_platform/privacy/requests.py`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Compose 003 login with 007 listings and fresh 008 availability. Carry only opaque public selection references across a validated return path. Rebuild the review for the current subject. Pass the explicit decision to 009 and keep the original operation key until resolved. Restore focus to changed fields. Expose 013 support intake via fixtures until integrated.

**Proposed evidence** · Book from a narrow Arabic page, sign in, change locale and replace the fee before acceptance. Require new review. Disconnect after commit, reload history and compare reference. Move and cancel with keyboard only and AI unavailable.

**Stop or rollback** · Accidental repeated submit → freeze review entry, preserve lookup and support. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Review interruption

For W05–W07 return from registration to a validated selection, never an arbitrary redirect. On a changed fee announce old and new values, clear prior acceptance and return focus to review. An expired slot returns to alternatives with filters intact. If lookup is unresolved show a pending state and support, with no new submit. Require the original local day, zone and fee on a printable receipt.

Review against [user flows](../../docs/master/USER_FLOWS.md) · [wireframe specifications](../../docs/master/WIREFRAME_SPECIFICATIONS.md) · [localization plan](../../docs/master/LOCALIZATION_PLAN.md).
