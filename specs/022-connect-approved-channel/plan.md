# Implementation Plan: Connect one approved channel

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Approve one connector only. Repeat separately for each extension. Admit one versioned connector per approval with a default-off adapter. Programme phase 13 · EXT-01 · P3.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 015, 020, 024. Use 015 and 020 as the communications example. Require phase 11 only for financial dependencies. No vendor selected. Each connector, native client, telemedicine or voice programme needs separate approval and estimation.
- **Entry evidence** · Per-connector necessity, costs and privacy review signed.
- **Surfaces** · C10
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T24 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · In a single selected sandbox, 100 replayed events cause no duplicate effect, 20 withdrawals allow zero later writes and the unrelated clinic remains available. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D04, D05, D08, D09 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `frontend/vite.config.ts`, `support/handoff_notifier.py`. Proposed phase locations include `clinic_platform/integrations/adapters.py`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Use a synthetic approved-channel fixture until selection. Resolve scope from a verified link, preview minimal outbound fields, validate source and event version, deduplicate inbox and delegate only to existing services. Recheck live consent and link revision before dispatch and commit. Fence in-flight work on unlink, revoke credentials, reconcile uncertain remote outcomes and request derivative deletion.

**Proposed evidence** · Use one sandbox fixture, resend an identical and altered event, disconnect during a paused worker and attempt a cross-clinic replay. Verify revocation in the vault, deletion receipts, field allowlist and unaffected manual workflows. Apply the selected portfolio row as an additional gate.

**Stop or rollback** · Vendor drift → per-connector stop switch and revoke keys. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Selection evidence

Record sponsor, field allowlist, geography, demand, deletion path, consent version, monthly ceiling and manual fallback per option. Require a different review for voice recording, transcription and automated phone calls. Gate Egyptian voice on 200 additional voice cases. Require reviewed transcripts and keypad fallback. Keep remote visits disabled pending approval. Validate domain isolation for branded hosts and reject offline writes or cached private visits on installable clients. A channel trial conveys no approval for another option.

Review against [feature portfolio](../../docs/master/FEATURE_PORTFOLIO.md) · [ai evaluation plan](../../docs/master/AI_EVALUATION_PLAN.md).
