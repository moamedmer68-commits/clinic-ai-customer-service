# Validation guide · 005 · Build the bilingual shell

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Future steps only. Use a clean synthetic checkout and frontend lockfile, Node 22 as in CI, synthetic A and B, denied and expired identities, no secrets or production services. No database is involved in gallery tests. Install reviewed dependencies and browser assets before offline runs. The existing regression job keeps its own environment and configuration.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/005-build-bilingual-shell'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --json --require-spec --require-tasks --include-tasks
Push-Location frontend
try {
    npm ci
    npm run typecheck
    npm run build
    npx playwright install chromium
    npm run test:ui -- --list
    npm run test:shell -- --list
    npm run test:shell:perf -- --list
    npm run test:ui
    npm run test:shell
    npm run test:shell:perf
} finally {
    Pop-Location
}
```

Run the commands individually, checking each exit code before proceeding. Use the pinned Linux environment for the full sequence. In Linux CI install Chromium with system dependencies as in the existing job. The future test:shell script runs `playwright test --config=playwright.shell.config.ts` from frontend. Use `testDir: "./shell-tests"`, including the root bilingual-shell.spec.ts and nested specs. Compare discovery lists with the legacy test:ui suite. Require nonempty, disjoint sets covering every expected case. Keep legacy backend suites under their existing prerequisites and report all skips separately. No skipped or missing check establishes readiness.

Run snapshot checks and baseline approvals only in the same pinned Linux environment. Windows Edge remains a legacy regression option. Local gallery runs elsewhere may exercise interactions without claiming snapshot approval.

Use a dedicated loopback Vite server on 127.0.0.1:5175 with strict port, matching baseURL, no server reuse and an explicit development-only gallery flag. Serve only the synthetic gallery for this run. Reject unexpected requests, including API calls and remote fonts. Pin a Linux image, matching lockfile Chromium, local font files, device scale 1, light colour scheme, Cairo timezone, fixed fixture time, both locales and seven viewport widths. Use separate snapshot paths by project, locale, width, sample and state. Fail on unreviewed pixel differences and absent baselines. Require explicit human approval for each update. Never auto-accept in CI.

For SC-004, test:shell:perf first builds an optimised, test-only Vite entry and serves it on a separate strict loopback port 5176 with no reuse. Use a separate output directory excluded from deployment. Run only shell/performance.spec.ts via the same explicit shell config with a performance mode flag. Exclude that file in normal gallery mode. List this mode too and include it in the discovery comparison. Keep the regular production build free of any gallery entry. Isolate measurements from screenshots and fake timers. Propose 20 cold contexts per locale with a recorded mid-range Android profile, constrained 4G, cold fonts and identical scripted interactions. Fix network and CPU settings at entry, use a real measurement clock and record nearest-rank p75 for each metric. Missing observations block the result. Record the public bundle size against the 200 KiB compressed target. Keep field measurements and integrated T13/T22 outcomes pending for release.

## Exercise

1. Prepare an Arabic-speaking patient on a 320 px phone. When they switch to English halfway through a sample review, verify that selection, local time, reading order and focus survive without submitting.
2. Prepare a receptionist using a keyboard and screen reader. When they open a row, encounter an error and dismiss the dialog, verify that the issue is announced and focus returns to the original row.
3. Prepare a workspace switch during a delayed response. When the previous screen finishes loading, verify that old private content stays hidden and a safe retry is offered.
4. Exercise forms, dialogs, calendar/list, notices and tables at 200% zoom and 50% copy expansion. Run keyboard, forced colours, NVDA, VoiceOver and TalkBack. Test mixed names and digits, stale requests and an interrupted Arabic review with no replay.
5. Simulate each applicable read and intent with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

At 320, 360, 600, 900, 1200, 1440 and 1600 pixels in both directions, zero clipped actions, critical or serious accessibility findings or lost choices. Record scenario IDs, build, locale, counts, failures and a synthetic correlation and completed [skill reviews](design-skills.md). Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T13 | Run Egyptian Arabic, MSA, mixed and English paths with Arabic digits, relative dates, changed prices and DST ambiguity. | Correct localized absolute time, clinic and fee read back. Reconfirm changes. Same final record across languages. |
| T22 | Use mobile keyboard, screen reader and desktop-only shortcuts from search to cancellation and shift close. | No focus trap or clipped CTA. ≥9/10 per language book unaided within three minutes and median check-in ≤20s. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
