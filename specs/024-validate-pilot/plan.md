# Implementation Plan: Validate a controlled pilot

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Assess one consented cohort and sign its outcome. Use bounded clinic cohorts and a signed outcome for each. Programme phase 15 · PIL-01 · P1.

## Technical Context

Evidence review against the versioned web, API, PostgreSQL 16 and worker release candidate. No new production service.

- **Dependencies** · 023. Use synthetic scorecards until separate written pilot approval. Require at least 90% unaided completion per language before exposure. Later extensions repeat readiness and a relevant canary. Regular deployment percentages are separate.
- **Entry evidence** · Named owner, legal clearance, staffed rollback authority and explicit release permission.
- **Surfaces** · All enabled surfaces in the candidate manifest.
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T25 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · Each wave has at least seven stable days and 50 distinct confirmed visits, zero isolation or overlap incidents and one explicit owner decision before expansion. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D01, D03, D04, D05, D07, D08 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `deployment/staging_smoke.py`, `docs/GAPS.md`. Proposed phase locations include `deployment/runbooks/pilot.md`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

After 023, verify legal, clinic, staffing, incident and recovery evidence. Reconcile each signed import before exposure. Review alerts and receipts daily. Deduplicate events and exclude tests. Record raw and eligible conversion, language and device only above approved privacy thresholds. On incident freeze flags, page operations and privacy, preserve evidence, maintain a staffed contact path and require fresh acceptance.

**Proposed evidence** · Simulate six days with 60 confirmations, then seven days with 49, then a clean seven with 50. Require hold, hold and eligibility for review only. Compare available review conversion against the 70% target, publish raw conversion including lost slots separately and inject a false receipt to force stop.

**Stop or rollback** · Incident → freeze cohort, preserve receipts, reconcile and restore last compatible build. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Decision example

Of 100 authenticated review starts with 10 lost slots and 63 distinct confirmations, raw completion is 63%, lost-slot rate is 10% and eligible completion is 70%. Report all three. Meeting the conversion target does not waive unresolved incidents, volume, stability or owner approval. Track core availability against 99.9% over 30 days separately. Proposed severity-one response targets are acknowledgment within 10 minutes and containment within 30. Require named on-call and privacy owners before admitting a cohort.

Review against [mvp scope](../../docs/master/MVP_SCOPE.md) · [devops plan](../../docs/master/DEVOPS_PLAN.md) · [risk register](../../docs/master/RISK_REGISTER.md).
