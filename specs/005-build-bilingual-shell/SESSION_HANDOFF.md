# Feature 005 session handoff

**2026-12-28** · Branch `feature/005-build-bilingual-shell` · Worktree `.worktrees/005`.

## Status

Spec Kit implementation preflight resolved this feature with `research.md`, `data-model.md`, `contracts/`, `quickstart.md` and `tasks.md`. The `requirements.md` checklist has **17 checked and zero unchecked**. No `.specify/extensions.yml` is present. The checklist covers requirements quality. **0 of 48 tasks completed, 48 remaining.** Preparatory design findings are recorded for T046.

The [entry record](entry.md) contains the proposed interaction, error, capability and performance freeze. Obtain the owner decision and record the assigned Arabic reviewer before checking T001 or starting the gallery. The local development scope and palette evaluation were requested for this session. The feature uses synthetic fixtures and has no delivery dependency on Feature 001. The existing routes, backend and legacy frontend files have no changes on this branch.

## Revisions and file inventory

| Revision | Scope |
| --- | --- |
| `e7b8a40` | Baseline bilingual interaction, design review and browser planning |
| `edc0d21` | Ratified constitution and associated governance on the Feature 005 branch |
| Commit containing this handoff | Entry baseline, design preflight, and ratification links in `plan.md`, `tasks.md` and `design-skills.md`. Use `git log -1 --format=%h -- specs/005-build-bilingual-shell/SESSION_HANDOFF.md` for its hash. |

## Verified legacy baseline

- Node 24.19.0, npm 11.17.0, Playwright 1.65.1 and Edge 159.0.4402.78 on Windows. Installed with the committed lockfile from the npm cache.
- `npm run build` passed and includes `tsc --noEmit`. Vite emitted 59.50 kB gzipped JS and 5.25 kB gzipped CSS for the legacy production entry. SC-004 requires the future gallery build and pinned Linux/Node 22 measurements.
- Existing suite with a separately managed loopback Vite process: **19 passed, 0 failed, 2 opt-in cases skipped**. The unchanged Windows webServer invocation scheduled the same cases but hung without its final summary. The successful rerun used an ignored config derived from the legacy config with only the server, test paths and output paths adjusted.
- The opt-in isolated-backend case then ran separately on loopback with a fresh synthetic SQLite database and disabled provider keys: **1 passed**. The credential-based demo remains skipped. In total, **20 of the 21 legacy cases have passing results** across the two runs. The opt-in legacy probe uses temporary data and is not gallery or Feature 002 validation.
- The [design review](design-review.md) records all 14 width/locale observations, contrast calculations, source guidance and the six local screenshots. View `frontend/test-results/baseline-005/matrix.json` and the PNGs in that directory. The latter is ignored by Git and is not a reviewed snapshot baseline. Computer Use host unavailable. Playwright was used for baseline application inspection.

## Resume

1. Open the Feature 005 worktree. Run `git branch --show-current` and `git status --short --branch`. Review the [entry record](entry.md), record the owner's decisions and assign the Arabic reviewer.
2. In PowerShell set `$env:SPECIFY_FEATURE_DIRECTORY='specs/005-build-bilingual-shell'` and `$env:SPECIFY_FEATURE_NO_PERSIST='1'`. From this worktree run `& ../../.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --json --require-spec --require-tasks --include-tasks` or use its own environment if provisioned.
3. Reapply `$speckit-implement` starting with T001 and continue at T046. Use the preflight proposals to design T002–T004. Keep the legacy and gallery suites separate. Use the [validation guide](quickstart.md) for both locales, the viewport matrix and optimized performance measurements. Record actual human review in T042 and T043 separately from automated results.
4. To preview the current login, run `npm ci` inside `frontend/`. Check `Get-NetTCPConnection -LocalPort 65534 -State Listen -ErrorAction SilentlyContinue` and proceed only if the port has no listener. Set `$env:CAREDESK_TEST_API_PORT='65534'` and run `npm run dev -- --port 5185`, then open `http://127.0.0.1:5185/`. Keep the API port unbound and use the page for visual inspection and language switching. The gallery route will be introduced under T005.
5. For baseline regressions, run `npm run build` and `npm run test:ui` from `frontend/`. If the Windows Playwright server shutdown hangs, keep the independently launched port 5185 server running and use `npm run test:ui -- --config=test-results/baseline-005/playwright.baseline.config.ts --reporter=line` while the ignored local config is present. The config imports the existing one, resolves the same `./tests` directory, omits `webServer`, and sets `use.baseURL` to the independently launched server. The repository's `deployment/verify_browser_backend.py` describes the separate temporary SQLite/API harness for the opt-in isolated test.
