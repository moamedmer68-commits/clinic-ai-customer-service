# Implementation Plan: Rehearse release and recovery

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Restore, reconcile, exercise outage and measure targets. Rehearse promotion of the same signed build in synthetic staging. Programme phase 14 · REL-01 · P0.

## Technical Context

Evidence review against the versioned web, API, PostgreSQL 16 and worker release candidate. No new production service.

- **Dependencies** · 002, 010, 011, 012, 013. Requires all pilot phases 1–8. Repeat this gate for each enabled extension. Account for every T01–T24 scenario, separating disabled portions with signed scope decisions. This is no authority to deploy.
- **Entry evidence** · Frozen release candidate and synthetic staging evidence.
- **Surfaces** · All enabled surfaces in the candidate manifest.
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T01, T02, T03, T04, T05, T06, T07, T08, T09, T10, T11, T12, T13, T14, T15, T16, T17, T18, T19, T20, T21, T22, T23, T24 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · Recovery loses at most five minutes of data and restores service within 60 minutes, with zero unexplained missing receipts, unresolved high or critical findings or repeated side effects. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D01, D02, D03, D04, D05, D06, D07, D08 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `Dockerfile`, `compose.staging.yml`, `.github/workflows/ci.yml`, `deployment/verify_staging_recovery.py`. Proposed phase locations include `deployment/runbooks/cutover.md`, `tests/load/booking.js`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Require dependency and secret checks, schema and API diffs, SBOM, signed non-root image, real restricted-role PostgreSQL tests and negative Vite/Nginx proxy parity. Rehearse additive change under a single migration lock, mixed clients and isolated delivery sink. Fence writers and workers, restore encrypted base plus WAL, keys and objects. Reapply holds, deletion and revocations. Reconcile both sides of the loss window before reopening. Preserve previous compatible digest and flags.

**Proposed evidence** · Warm 10 min, sustain 45 min, spike 2× for 10 min and soak 8 h at 70% with ≥1,000 samples per class. Require p95 reads/search/slots/writes ≤300/500/350/750 ms, unexpected 5xx below 0.1% at forecast. Repeat denial and positive paths after failover. Exercise keyboard, screen readers and Arabic on constrained mobile.

**Stop or rollback** · Gate failure → retain current release, remediate and repeat rehearsal. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Evidence matrix

Separate ephemeral CI, isolated full-scale staging and approved production boundaries. Record artifact provenance, release lock, tested restore point, health split and undo authority. For 10, 100, 1,000 and 10,000 clinics use proposed peak rates of 6, 56, 556 and 5,556 requests/s respectively. Select the signed tier before testing. Include skewed demand, a 100-way slot race, worker restart, cross-tenant saturation, stream revocation and unavailability of model and payment providers. Time recovery from the declared outage, compare the last durable event to the restore point, verify deletion and grants, reconcile all external effects and repeat T01–T24 for enabled paths.

Review against [devops plan](../../docs/master/DEVOPS_PLAN.md) · [testing strategy](../../docs/master/TESTING_STRATEGY.md) · [performance plan](../../docs/master/PERFORMANCE_PLAN.md) · [database migration plan](../../docs/master/DATABASE_MIGRATION_PLAN.md) · [gap analysis](../../docs/master/GAP_ANALYSIS.md).
