# Feature 005 verification evidence

**2026-12-28** · Branch `feature/005-build-bilingual-shell` · Worktree `.worktrees/005` · Task T045

## Environment and prerequisites

- OS / runtime: Windows local workstation, Node `24.19.0`, npm `11.17.0`, Playwright `1.65.1` (bundled Chromium for gallery & performance; Edge `159.0.4402.78` for legacy regression).
- Spec Kit discovery (`check_prerequisites.py --json --require-spec --require-tasks --include-tasks`): resolved `specs/005-build-bilingual-shell` with `research.md`, `data-model.md`, `contracts/`, `quickstart.md`, and `tasks.md`.
- CI target: `.github/workflows/ci.yml` (`bilingual-shell` job) pins `ubuntu-24.04`, Node `22`, `npm ci`, lockfile Chromium, disjoint test discovery, `test:shell`, and `test:shell:perf`.

## Disjoint suite discovery

Verified programmatically across `test:ui -- --list`, `test:shell -- --list`, and `test:shell:perf -- --list`: all three suites are non-empty and strictly pairwise disjoint.

| Suite | Command | Spec files | Total cases |
| --- | --- | ---: | ---: |
| Legacy UI regressions | `npm run test:ui -- --list` | 4 (`tests/*.spec.ts`) | 21 |
| Synthetic bilingual shell | `npm run test:shell -- --list` | 11 (`shell-tests/**/*.spec.ts`, excl. perf) | 49 |
| Cold mobile performance | `npm run test:shell:perf -- --list` | 1 (`shell-tests/shell/performance.spec.ts`) | 1 |

## Verification results

| Check | Scope / profile | Pass | Fail | Skip | Notes |
| --- | --- | ---: | ---: | ---: | --- |
| `npm run typecheck` | `tsc --noEmit` across legacy + `src/ui/` | 1 | 0 | 0 | 0 TypeScript errors |
| `npm run build` | Regular production Vite entry (`dist/`) | 1 | 0 | 0 | `59.51 kB` gzip JS (`190.94 kB` raw), `5.25 kB` gzip CSS (`20.31 kB` raw). Gallery code is gated behind `import.meta.env.DEV && import.meta.env.VITE_CAREDESK_SHELL_GALLERY === "1"` and excluded from production bundles. |
| Legacy `test:ui` | Loopback `127.0.0.1:5185` with unbound `CAREDESK_TEST_API_PORT=65534` and `playwright.baseline.config.ts` (12.7 s) | 19 | 0 | 2 | The 2 skipped cases are the opt-in backend integration tests (`isolated-backend.spec.ts`, `real-backend.spec.ts`). Zero regressions on the default route. |
| Gallery `test:shell` | Loopback `127.0.0.1:5175` strict port, `playwright.shell.config.ts`, Chromium, zero external/API requests (22.6 s) | 49 | 0 | 0 | Covers 14 width×locale layout + 200% zoom + 50% copy expansion checks, 16 visual/state captures, 3 `axe-core` WCAG 2.2 AA & forced-colours/reduced-motion scans, 4 bilingual review/timeout/changed-terms/unknown-fee flows, 2 desk keyboard/dialog/removed-row flows, 1 announcements check, 1 controls check, 2 discovery checks, 1 dictionary/i18n parity & 6 Arabic plural check, 2 session/logout/expiry/`pageshow`/`popstate` checks, and 3 stale `A → B → A` + v1 error mapping checks. |
| Performance `test:shell:perf` | Isolated optimized `vite.shell.config.ts` build served on `127.0.0.1:5176`, Pixel 5 emulation, 4× CPU slowdown, constrained 4G (`1.6 Mbps` down / `0.75 Mbps` up / `150 ms` RTT), cold cache & fonts, 20 cold contexts per locale (2.2 m) | 1 | 0 | 0 | All SC-004 budgets passed locally (see table below). |

### Cold Pixel 5 performance measurements (`SC-004` local Windows run)

| Locale | Cold samples | Compressed public assets (target ≤ 204,800 B / 200 KiB) | p75 LCP (target ≤ 2,500 ms) | p75 INP (target ≤ 200 ms) | p75 CLS (target ≤ 0.1) | Result |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `en-EG` | 20 | 200,763 B (196.1 KiB) | 992 ms | 160 ms | 0.065 | Pass |
| `ar-EG` | 20 | 200,763 B (196.1 KiB) | 1,020 ms | 136 ms | 0.065 | Pass |

Earlier run before INP optimizations failed `en-EG p75 INP` at `248 ms`. Caching `Intl.DateTimeFormat`, `Intl.NumberFormat`, and `Intl.PluralRules` instances per locale, removing redundant `useLayoutEffect` `lang`/`dir` flips, moving `localStorage.setItem` post-paint, and adding `touch-action: manipulation` + `contain: layout style` reduced `en-EG p75 INP` from `248 ms` to `160 ms` and `ar-EG p75 INP` to `136 ms`.

## Rollback to legacy shell

- The gallery is strictly opt-in behind `import.meta.env.DEV && import.meta.env.VITE_CAREDESK_SHELL_GALLERY === "1"` in `frontend/src/App.tsx` and `--mode shell` in `frontend/vite.config.ts`.
- Leaving `VITE_CAREDESK_SHELL_GALLERY` unset (default) or running `npm run build` / `npm run dev` renders `LegacyApp` with zero runtime dependency on `src/ui/` fixtures.

## Open acceptance gates (not claimed satisfied)

1. **Pinned Linux CI & visual snapshot baseline approval (`T040` / `SC-002`)**: Run the `bilingual-shell` CI job on `ubuntu-24.04` / Node 22, human-review the captured Linux screenshots, commit approved baselines under `frontend/shell-tests/snapshots/`, and let CI enforce `CAREDESK_SHELL_STRICT_SNAPSHOTS=1`.
2. **Manual assistive-technology & disabled-participant testing (`T042` / `SC-001`)**: Record actual NVDA, VoiceOver, TalkBack, and disabled-participant results in [accessibility.md](accessibility.md).
3. **Independent two-reviewer bilingual walkthrough (`T043` / `SC-003`)**: Complete and sign off [review.md](review.md) with two independent reviewers including a native Arabic reviewer.
4. **Native `computer-use:computer-use` walkthrough (`T047`)**: Recorded transparently as unavailable in this Windows host; live browser interaction paths were verified via Playwright Chromium.
5. **Integrated release verification (`T13`, `T22`, field CWV)**: Deferred to integrated feature delivery and release readiness.
