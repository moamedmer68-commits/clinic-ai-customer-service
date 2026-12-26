# Phase 0 research · 005 · Build the bilingual shell

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Use shared semantic tokens and typed component states.

**Rationale** · One translated action must behave the same on mobile and at a reception desk.

**Alternative considered** · Forked RTL pages duplicate logic and drift on errors.

## Dependency and evidence review

Freeze interaction samples after baseline review. Brand approval and complete page delivery stay with the owner and individual feature teams. The phase requires the following evidence before delivery. Approved interaction principles, sample responses and Arabic reviewer.

| Programme evidence | Why it matters |
| --- | --- |
| UX-01 | WCAG 2.2 AA target on all shipped flows, no clipped action or keyboard dead end |

**Validation that could overturn the choice** · Exercise forms, dialogs, calendar/list, notices and tables at 200% zoom and 50% copy expansion. Run keyboard, forced colours, NVDA, VoiceOver and TalkBack. Test mixed names and digits, stale requests and an interrupted Arabic review with no replay. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D01, D02 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.

## Tooling and isolation

The existing Playwright config collects ./tests, starts Vite on 5174 and selects Edge on Windows. Use a sibling suite and independent config for frozen Chromium snapshots. Preserve the existing test:ui job and its backend-specific gates. Review the scanner and lockfile separately. The [skill inventory](design-skills.md) specifies required design reviews. Fixture-only decisions need no new storage, server calls or audit writer.
