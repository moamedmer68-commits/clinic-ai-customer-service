# Validation guide · 007 · Discover verified providers

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/007-discover-providers'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/discover_providers
```

## Exercise

1. Prepare a guest searching in Arabic or English. When they combine specialty, doctor or clinic name, governorate, area, gender preference, fee and date, verify that matching verified choices show the selected service and practice.
2. Prepare two namesakes offering different visit types. When a guest compares them and returns from a profile, verify that references and comparable prices remain distinct and filters survive.
3. Prepare a printed clinic code for a suspended practice. When a visitor follows it, verify that no booking action or private detail appears and another search remains available.
4. Test Arabic aliases and mixed digits with the same names in two branches. Compare fees with one missing, return via Back, switch locale mid-page, suspend the first result and rescan its printed code with AI unavailable.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

All 50 approved bilingual searches place the expected alias in the first five, 95% return within 500 ms and no suspended result survives refresh. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T01 | Seed two verified doctors with identical Arabic and English names. Search and select second. | Different references, practice and specialty displayed. Only selected doctor receives visit. Assistant asks when ambiguous. |
| T10 | Remove provider credentials, force quota, slow response and graph failure. | Core readiness, discovery, direct booking, existing valid decisions and staffed support still operate. No invented success. |
| T13 | Run Egyptian Arabic, MSA, mixed and English paths with Arabic digits, relative dates, changed prices and DST ambiguity. | Correct localized absolute time, clinic and fee read back. Reconfirm changes. Same final record across languages. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
