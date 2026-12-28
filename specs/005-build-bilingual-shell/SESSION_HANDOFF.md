# Feature 005 session handoff

**2026-12-28** · Branch `feature/005-build-bilingual-shell` · Worktree `.worktrees/005` · Synthetic local implementation and automated verification complete.

## Status

- Completed and checked **44 of 48 tasks** in [tasks.md](tasks.md): T001–T039, T041, T044, T045, T046, and T048.
- **4 tasks remain explicitly open** for human sign-off / pinned Linux CI / host capability:
  - **T040 (`SC-002`)**: `frontend/shell-tests/shell/visual.spec.ts` runs across all 7 widths × 2 locales (14 layout renders) plus 20 asynchronous/authority state captures. Pinned Linux (`ubuntu-24.04`, Node 22) baseline screenshot generation, human review, and committing approved snapshots under `frontend/shell-tests/snapshots/` remain pending before strict pixel diffs activate.
  - **T042 (`SC-001`)**: Automated `axe-core` WCAG 2.2 AA, 200% zoom, 50% copy expansion, forced colours, and reduced motion all passed. Manual NVDA, VoiceOver, TalkBack, and disabled-participant trials remain open in [accessibility.md](accessibility.md).
  - **T043 (`SC-003`)**: Two-reviewer independent bilingual walkthrough protocol is prepared in [review.md](review.md); actual human sign-off (including native Arabic reviewer) remains open.
  - **T047**: `web-design-guidelines`, `modern-web-guidance`, and `design-taste-frontend` reviews, fixes, and retests are recorded in [design-review.md](design-review.md). Left open solely because the native `computer-use:computer-use` host pipe was unavailable on this machine (equivalent journeys were verified via Playwright Chromium).

## Implementation summary

- **Visual system & primitives** (`92cac28`): `frontend/src/ui/brand/`, `tokens.css`, `typography.css`, `layout.css`, `motion.css`, self-hosted `IBM Plex Sans Arabic` (400/600/700 + OFL), `controls/Inputs.tsx`, `feedback/States.tsx`, `overlays/Dialog.tsx`, and [identity.md](identity.md).
- **Bilingual shell, fixtures & opt-in entry**: `frontend/src/ui/locale/` (cached `Intl` formatters, `LocaleProvider`, `messages.ts` with 6 Arabic plurals and parity with `i18n.ts`), `navigation/` (`Shell.tsx`, `PatientNav.tsx`, `WorkNav.tsx`), `visits/` (`VisitSummary.tsx`, `TimeChoice.tsx`), `work/WorkList.tsx`, `fixtures/` (`ShellGallery.tsx`, `PatientSample.tsx`, `DeskSample.tsx`, `AuxiliarySamples.tsx`, `state.ts`, `decision.ts`, `gallery.css`), `shell-preview/`, `vite.shell.config.ts`, `playwright.shell.config.ts`, opt-in dev-only mount in `frontend/src/App.tsx`, and `bilingual-shell` CI job in `.github/workflows/ci.yml`.
- **Evidence & review docs**: [entry.md](entry.md), [samples.md](samples.md), [contrast.md](contrast.md), [design-review.md](design-review.md), [accessibility.md](accessibility.md), [review.md](review.md), and [evidence.md](evidence.md).

## Verified local results

- `npm run typecheck` and `npm run build`: **Passed** (`dist/assets/index-*.js` 59.51 kB gzip, `index-*.css` 5.25 kB gzip; production build excludes `ShellGallery`).
- Disjoint discovery check: **Passed** — `test:ui` (4 files / 21 cases), `test:shell` (11 files / 49 cases), `test:shell:perf` (1 file / 1 case) are non-empty and pairwise disjoint.
- Legacy UI regressions (`test:ui` via loopback port 5185): **19 passed, 0 failed, 2 opt-in skipped**.
- Bilingual shell gallery (`test:shell` via `playwright.shell.config.ts`): **49 passed, 0 failed, 0 skipped** (0 WCAG 2.2 AA violations across both locales and all views).
- Cold Pixel 5 performance (`test:shell:perf`, 4× CPU slowdown, constrained 4G, 20 cold contexts per locale): **1 passed, 0 failed, 0 skipped**:
  - `en-EG`: gzip `200,763 B`, p75 `LCP 992 ms`, p75 `INP 160 ms`, p75 `CLS 0.065`
  - `ar-EG`: gzip `200,763 B`, p75 `LCP 1,020 ms`, p75 `INP 136 ms`, p75 `CLS 0.065`

## Local reproduction & next steps

```powershell
Push-Location frontend
$env:PLAYWRIGHT_BROWSERS_PATH = (Resolve-Path test-results/browsers).Path
npm run typecheck
npm run build
npm run test:shell -- --reporter=line
npm run test:shell:perf -- --reporter=line
Pop-Location
```

To inspect the interactive gallery manually:

```powershell
Push-Location frontend
$env:VITE_CAREDESK_SHELL_GALLERY = '1'
npm run shell:dev
# Open http://127.0.0.1:5175/?lang=ar-EG or ?view=staff&lang=ar-EG
Pop-Location
```

Keep this branch local and unmerged until pinned Linux CI runs, Linux visual baselines are human-approved (`T040`), and manual AT / independent bilingual reviews (`T042`, `T043`) are completed.
