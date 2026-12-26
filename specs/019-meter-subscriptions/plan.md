# Implementation Plan: Meter subscriptions

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Change plan without losing upcoming visits. Separate entitlement checks from access policy and settlement. Programme phase 11 · FIN-02 · P2.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 012, 016, 024. Pilot remains a manually agreed no-charge arrangement. Rates, trial terms and merchant approval stay open under D07. Assistant usage can remain zero with AI disabled.
- **Entry evidence** · Provider sandbox and accountant-approved journal rules.
- **Surfaces** · C09, A05
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T19 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · For 100 repeated renewal events one period and charge survive, no cap is exceeded and all scheduled visits remain manageable through downgrade. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D04, D07 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `support/staff_routes.py`, `frontend/src/api.ts`. Proposed phase locations include `clinic_platform/billing/ledger.py`, `frontend/src/features/finance/Close.tsx`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Shadow-meter first. Model Free, Basic, Professional and Premium using BUSINESS_MODEL hypotheses. Proposed trial 14 days without automatic conversion. Activate upgrades only on verified 016 collection. Schedule downgrade at renewal. Reserve seats for invitations and reconcile expiry. Propose day 0, 3 and 6 reminders with restricted mode after seven days. Retain refunds and reconciliation.

**Proposed evidence** · Race final seats, replay a collection across the period boundary, downgrade below branch count and fail the next renewal. Verify no silent overage, no double charge and access to all booked visits before and after recovery.

**Stop or rollback** · Provider mismatch → pause checkout and changes, keep reconciliation and refunds staffed. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Period boundary

Treat all package prices as hypothetical. A quote includes plan revision, effective date, currency, tax assumption and renewal consent. On upgrade revalidate after payment before expanding limits. At renewal create one new current period and retain the old one. On cancellation retain existing visits and export rights. A quota reservation on an invitation must be released on rejection or expiry. Distinguish usage alerts from automatic paid overage.

Review against [business model](../../docs/master/BUSINESS_MODEL.md) · [cost estimation](../../docs/master/COST_ESTIMATION.md).
