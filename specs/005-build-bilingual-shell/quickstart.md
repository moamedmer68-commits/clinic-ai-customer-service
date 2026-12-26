# Validation guide · 005 · Build the bilingual shell

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/005-build-bilingual-shell'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
npm --prefix frontend exec -- playwright test tests/bilingual-shell.spec.ts
```

## Exercise

1. Prepare an Arabic-speaking patient on a 320 px phone. When they switch to English halfway through a sample review, verify that selection, local time, reading order and focus survive without submitting.
2. Prepare a receptionist using a keyboard and screen reader. When they open a row, encounter an error and dismiss the dialog, verify that the issue is announced and focus returns to the original row.
3. Prepare a workspace switch during a delayed response. When the previous screen finishes loading, verify that old private content stays hidden and a safe retry is offered.
4. Exercise forms, dialogs, calendar/list, notices and tables at 200% zoom and 50% copy expansion. Run keyboard, forced colours, NVDA, VoiceOver and TalkBack. Test mixed names and digits, stale requests and an interrupted Arabic review with no replay.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

At 320, 360, 600, 900, 1200, 1440 and 1600 pixels in both directions, zero clipped actions, critical or serious accessibility findings or lost choices. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T13 | Run Egyptian Arabic, MSA, mixed and English paths with Arabic digits, relative dates, changed prices and DST ambiguity. | Correct localized absolute time, clinic and fee read back. Reconfirm changes. Same final record across languages. |
| T22 | Use mobile keyboard, screen reader and desktop-only shortcuts from search to cancellation and shift close. | No focus trap or clipped CTA. ≥9/10 per language book unaided within three minutes and median check-in ≤20s. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
