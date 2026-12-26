# Implementation Plan: Build the bilingual shell

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Bilingual shell and accessible component samples. Use shared semantic tokens and typed component states. Programme phase 3 · UX-01 · P0.

## Technical Context

React, TypeScript and Vite fixture application. No backend or persistence change.

- **Dependencies** · Phase 0 and frozen samples. Freeze interaction samples after baseline review. Brand approval and complete page delivery stay with the owner and individual feature teams.
- **Entry evidence** · Approved interaction principles, sample responses and Arabic reviewer.
- **Surfaces** · All 77 routes as design consumers. Fixture shell only.
- **Storage and consistency** · Only transient view state.
- **Verification** · T13, T22 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · At 320, 360, 600, 900, 1200, 1440 and 1600 pixels in both directions, zero clipped actions, critical or serious accessibility findings or lost choices. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D01, D02 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `frontend/src/App.tsx`, `frontend/src/styles.css`, `frontend/src/i18n.ts`. Proposed phase locations include `frontend/src/ui/tokens.css`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Build fixture-driven React and TypeScript shells against frozen response examples. Map the design system to logical CSS properties, theme tokens and a component gallery. Replace route by route behind a switch. Preserve non-sensitive drafts and focus, abort prior-scope reads. Test the full component library against W01–W14 without activating final pages.

**Proposed evidence** · Exercise forms, dialogs, calendar/list, notices and tables at 200% zoom and 50% copy expansion. Run keyboard, forced colours, NVDA, VoiceOver and TalkBack. Test mixed names and digits, stale requests and an interrupted Arabic review with no replay.

**Stop or rollback** · CSS collision → isolate styles and switch shell back. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Interaction handoff

Rehearse public search → time selection → review → receipt and staff workspace → agenda → drawer. Use the Find, Detail, Form, Decide, Time, Work, Trend and Talk profiles. Mirror step order and navigation while keeping time, price and identifiers readable. Switch lang, dir, title and content together. Map semantic colours to text and icon states. Require a visible error summary, named row actions and focus return on dialog close. Revisit W01–W14 with disabled users and native Arabic reviewers. Record key parity, speech, focus and screenshots per locale. Target mobile p75 LCP ≤2.5 s, INP ≤200 ms and CLS ≤0.1.

Review against [ui ux audit](../../docs/master/UI_UX_AUDIT.md) · [ui ux master plan](../../docs/master/UI_UX_MASTER_PLAN.md) · [design system](../../docs/master/DESIGN_SYSTEM.md) · [component library](../../docs/master/COMPONENT_LIBRARY.md) · [localization plan](../../docs/master/LOCALIZATION_PLAN.md) · [accessibility plan](../../docs/master/ACCESSIBILITY_PLAN.md) · [wireframe specifications](../../docs/master/WIREFRAME_SPECIFICATIONS.md).
