# Validation guide · 007 · Discover verified providers

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use the isolated 007 worktree, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and the marked disposable PostgreSQL 16 service from the [006 test harness](../../tests/verify_clinic_directory/README.md). The worktree reuses the repository's ignored virtual environment for Spec Kit. These PowerShell 5.1 commands assume the worktree lives under `.worktrees/007`.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/007-discover-providers'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
& ../../.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --require-tasks --include-tasks --json
$worktreeRoot = (Get-Location).Path
$repoRoot = (Resolve-Path ../..).Path
$testPasswordFile = Join-Path $repoRoot '.pytest-tmp-003-db/password'
docker run --rm --network caredesk-003-tests `
  -v "${worktreeRoot}:/workspace" `
  -v "${testPasswordFile}:/workspace/.pytest-tmp-003-db/password:ro" `
  -w /workspace -e PYTHON_DOTENV_DISABLED=1 -e PYTHONDONTWRITEBYTECODE=1 `
  caredesk-001-test-runner pytest -q -o cache_dir=/tmp/pytest_cache tests/discover_providers tests/verify_clinic_directory
```

For the local UI, use the isolated `frontend/playwright.discovery.config.ts` with the actual browser channel installed on the workstation. The browser suite uses mocked public CAT responses. The PostgreSQL suite separately verifies the API against the restricted runtime role and current 006 source. Disable `PROVIDER_DISCOVERY_ENABLED` and rebuild without `VITE_PROVIDER_DISCOVERY_ENABLED=1` to revert. Revision `005_discover_providers` only adds the read adapter and can downgrade to `004_verify_clinic_directory` without deleting directory or audit records.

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
