# Implementation Plan: Extend local discovery

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Test area fallback and insurer validity after pilot. Use ephemeral coordinates with a deterministic area fallback. Programme phase 5 · CAT-02 · P2.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 007, 024. P2 even though discovery belongs to phase 5. Ratings require 021 only for that facet. 022 owns any live eligibility connector. No payer promise or automatic location request.
- **Entry evidence** · Approved sample listings and search relevance labels.
- **Surfaces** · G02, G04, G05
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T14, T24 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · Across 20 allowed, denied and interrupted searches, zero retained precise locations, expired network matches or unsupported coverage and rating claims. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D04, D09 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `frontend/src/App.tsx`, `frontend/nginx.conf`. Proposed phase locations include `clinic_platform/catalog/search.py`, `frontend/src/features/search/Results.tsx`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Extend 007 with a bounded nearby query. Check consent before forwarding any coordinates to an approved adapter. Disable payload tracing, avoid persistent distance caches and discard coordinates immediately. Join only effective branch terms. Add rating filters only against the published summary projection.

**Proposed evidence** · Deny location, revoke while loading, inspect synthetic telemetry for coordinates and compare keyboard list with map. Expire one agreement across two branches and withdraw the only eligible review. Verify the remaining filter choices.

**Stop or rollback** · Stale projection → purge and serve verified source or hide listings. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Eligibility at the boundary

Match branch and payer for the effective date. If a visit date is selected, verify that date before displaying acceptance. If there is no date, label the current effective period. Route directory corrections through reviewed platform taxonomy. A missing agreement must not be presented as insured. Location permission is separate from notification consent. Keep map orientation unchanged in RTL.

Review against [feature portfolio](../../docs/master/FEATURE_PORTFOLIO.md) · [localization plan](../../docs/master/LOCALIZATION_PLAN.md).
