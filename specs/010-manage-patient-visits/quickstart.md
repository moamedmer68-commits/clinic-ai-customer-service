# Validation guide · 010 · Manage patient visits

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/010-manage-patient-visits'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/manage_patient_visits
```

## Exercise

1. Prepare a guest who chose a branch, visit type and time. When they register or sign in and resume, verify that the same selection is shown with current price and terms for explicit review.
2. Prepare a patient who sees a timeout after confirming. When they reopen their upcoming visits, verify that the committed reference appears once or the unresolved outcome remains clearly pending.
3. Prepare an account switch during review. When the previous patient’s detail link is opened, verify that no other history appears and the new patient must select a visit again.
4. Book from a narrow Arabic page, sign in, change locale and replace the fee before acceptance. Require new review. Disconnect after commit, reload history and compare reference. Move and cancel with keyboard only and AI unavailable.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

At least 9 of 10 participants per language complete booking unaided within three minutes, at least 90% can change and cancel and zero users see foreign history. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T06 | Lose response after commit, retry same key, then change payload under same key. | Same receipt after re-authorisation, one effect, mismatched reuse 409. Unrelated actor sees nothing. |
| T10 | Remove provider credentials, force quota, slow response and graph failure. | Core readiness, discovery, direct booking, existing valid decisions and staffed support still operate. No invented success. |
| T13 | Run Egyptian Arabic, MSA, mixed and English paths with Arabic digits, relative dates, changed prices and DST ambiguity. | Correct localized absolute time, clinic and fee read back. Reconfirm changes. Same final record across languages. |
| T22 | Use mobile keyboard, screen reader and desktop-only shortcuts from search to cancellation and shift close. | No focus trap or clipped CTA. ≥9/10 per language book unaided within three minutes and median check-in ≤20s. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
