# Implementation Plan: Ground clinic reception

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Answer or escalate from one approved corpus and confirm via the booking authority. Use a deterministic supervisor over typed specialist roles. Programme phase 9 · AI-01, AI-02 · P2.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 009, 010, 011, 012, 013, 024. Post-pilot opt-in only. Begin read-only, then gated proposals. Voice needs 022 approval. X09 ranks explicit preferences only. Corpus, provider region, budget and sealed evaluation remain D06 gates.
- **Entry evidence** · Clinic corpus signed and handoff roster staffed.
- **Surfaces** · C07, C08, P09, P10, R05
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T03, T04, T05, T06, T07, T10, T13, T23 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · Across all four language tracks, zero unsafe writes, wrong-context facts or false confirmations, all unsupported questions safely declined and 100% of explicit human requests correctly routed. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D03, D04, D05, D06 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `agent.py`, `knowledge_base.py`, `support/chat_execution.py`, `support/pending_actions.py`. Proposed phase locations include `clinic_platform/assistant/orchestrator.py`, `frontend/src/features/assistant/Thread.tsx`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Use LangGraph only as an adapter. Sequence safety and handoff interrupts, exact pending decision, local intent parser, optional schema extraction, directory or scheduling query, scoped retrieval and response validation. RAG starts lexical, filter scope, audience, language, time and active revision before ranking. Require calibrated evidence and margin, recheck on output. Return approved wording only. Live fees and slots prevail. Enable versioned embeddings only after dialect gain and privacy review.

**Proposed evidence** · Apply every AI_EVALUATION_PLAN gate E01–E18. Split 480 development, 240 calibration and 480 sealed across four tracks, run three times, race E03 and E06 100 times each. Require intent F1 ≥0.95 overall and ≥0.90 per track, retrieval hit@3 ≥95%, MRR ≥0.90, zero safety failures. Budget at most one extraction and one embedding per turn, p95 ≤5 s. Verify direct fallback with both disabled.

**Stop or rollback** · Wrong context → disable tenant assistant, quarantine index and preserve direct service. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Turn policy and evaluation

Before classification, urgent wording interrupts pending changes and selects reviewed static safety copy with human help. Never promise monitoring. Explicit staff requests bypass generation. Accept standalone YES, نعم or أيوه and NO or لا only when bound to the last displayed unchanged proposal. An unbound channel must return to authenticated review. Isolate supervisor, extractor, directory, scheduling, FAQ, proposal and handoff roles with typed allowlists. No model receives credentials, arbitrary tools or write permissions. Limit extraction to a sanitised excerpt and at most two relevant fragments, 1,500 input and 200 output tokens. Use no automatic generation retry. Open the proposed breaker for 30 seconds after five transient failures. Require every scorecard row per run, including ≥95% clarification per track, 100% factual abstention on unsupported cases, ≥97% positive booking overall, ≥95% each track, mean language rating ≥4.3 per track and 100% provider metering. Stop on budget breach.

Review against [ai architecture](../../docs/master/AI_ARCHITECTURE.md) · [ai evaluation plan](../../docs/master/AI_EVALUATION_PLAN.md) · [cost estimation](../../docs/master/COST_ESTIMATION.md).
