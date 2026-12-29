# Implementation Plan: Discover verified providers

**Branch** `feature/007-discover-providers` · [Spec](spec.md) · Default-off isolated development under [owner decision 0.3.0](../../docs/master/OWNER_RATIFICATION_0.3.0.md).

## Summary

Find and compare two approved doctors without login. Read a revocable public projection. Programme phase 5 · CAT-01 · P1.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 005 and the versioned 006 contract at `f60827e`. Exercise the SCH read boundary against authorized synthetic schedule fixtures while 008 develops. Enable date filters only with live 008. Defer maps and insurer filters to 017 and verified rating filters to 021. Exclude sponsored rank.
- **Entry evidence** · [Authorized isolated-development fixtures and unresolved promotion evidence](entry.md).
- **Surfaces** · G01, G02, G03, G05, G06, G07
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T01, T10, T13 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · All 50 approved bilingual searches place the expected alias in the first five, 95% return within 500 ms and no suspended result survives refresh. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D01, D03, D04 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `frontend/src/App.tsx`, `frontend/nginx.conf`. Proposed phase locations include `clinic_platform/catalog/search.py`, `frontend/src/features/search/Results.tsx`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Index approved aliases and normalized search forms while preserving display spelling. Filter eligibility before paging. Key cursors to filters, locale and revision. Cache public facts for at most 60 seconds with synchronous invalidation. On uncertainty hide the listing. Resolve next availability through 008 on the primary.

The local adapter reads current 006 previews in a repeatable-read transaction and keeps no cached public facts. Its cursor stores only a digest of the verified query and result revision, an opaque reference and a 60-second expiry. Approved aliases and explicit fixture taxonomy mappings enter ranking through the CAT projection boundary. Measure pilot traffic before deciding on a durable index or projection cache.

**Proposed evidence** · Test Arabic aliases and mixed digits with the same names in two branches. Compare fees with one missing, return via Back, switch locale mid-page, suspend the first result and rescan its printed code with AI unavailable.

**Stop or rollback** · Stale projection → purge and serve verified source or hide listings. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Cross-feature query

A governorate query without a date can use directory facts alone. When a date is supplied intersect eligible offerings with live SCH results before producing a page. If SCH fails, explain that time filtering is unavailable and offer a deliberate return to directory-only search. Never silently discard the filter. Test W01–W04 with one withdrawn result between pages and a stale shared link.

Review against [product requirements](../../docs/master/PRODUCT_REQUIREMENTS.md) · [wireframe specifications](../../docs/master/WIREFRAME_SPECIFICATIONS.md).
