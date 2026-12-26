# Validation guide · 020 · Administer the platform

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/020-administer-platform'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/administer_platform
```

## Exercise

1. Prepare a super admin reviewing a suspension they proposed. When they attempt approval and another authorised reviewer then decides, verify that self-approval fails and the independent decision records its reason and effects.
2. Prepare a clinic owner requesting a theme change while the platform has stopped a service. When they submit a low-contrast theme and try to enable the service, verify that the unsafe theme is refused and the platform restriction remains in force.
3. Prepare a support operator viewing alerts and an assigned case. When the temporary grant expires, verify that only permitted masked metadata remains and no private conversation is accessible.
4. Try replaying a signed decision against a changed target, remove a reviewer mid-export and revoke a case. Compare platform and tenant switches, restore a previous safe revision and test keyboard navigation of a redacted overview.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

Every sensitive decision in 20 trials has a distinct reviewer, reason and traceable revision, with zero patient details in ordinary platform views and zero permanent support grants. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T14 | Run every [role and scope](../../docs/master/AUTHORIZATION_MATRIX.md) pairing against list, detail, write, nested file, background job and audit. | All applicable grants pass, every other attempt denied including missing context, stale grants, aggregate leakage and connection reuse. |
| T17 | Restore after approved deletion, then request export and retrieve old attachment and index entry. | Tombstones reapplied, no accessible copies, holds restricted and explained. |
| T21 | Submit same approval as originating operator, then independent decision, inspect alerts and restricted exports. | Self-approval denied. Audit reconstructs reviewer, reason and expiry. Raw patient detail absent from platform report. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
