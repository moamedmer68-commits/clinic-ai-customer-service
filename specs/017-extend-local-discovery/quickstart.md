# Validation guide · 017 · Extend local discovery

[Contract](contracts/interface.md) · [Records](data-model.md) · [Acceptance](spec.md)

## Preparation

Use an isolated checkout, synthetic tenants A and B and a denied actor. Block real credentials, live vendors, delivery and production data. Use Python 3.12 and disposable PostgreSQL 16 only where applicable. The first command verifies design discovery. The second is a **proposed future** test target after implementation. Missing or skipped suites are gaps.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/017-extend-local-discovery'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
.venv/Scripts/python.exe -m pytest -q tests/extend_local_discovery
```

## Exercise

1. Prepare a visitor refusing location access. When they choose a governorate and area manually, verify that the same eligible practices remain available in an accessible list.
2. Prepare an insurer agreement expiring at one branch. When a patient filters by network, verify that only current branch terms and an effective date appear without an individual coverage promise.
3. Prepare an unavailable map or unverified review summary. When a visitor returns to results, verify that location-free browsing works and unsupported rating filters remain hidden.
4. Deny location, revoke while loading, inspect synthetic telemetry for coordinates and compare keyboard list with map. Expire one agreement across two branches and withdraw the only eligible review. Verify the remaining filter choices.
5. Repeat each applicable read and mutation with missing authority, wrong clinic, withdrawn grant and an unavailable dependency. Require no foreign data or unverified success. Run both languages on user-facing paths.

## Evidence to retain

Across 20 allowed, denied and interrupted searches, zero retained precise locations, expired network matches or unsupported coverage and rating claims. Record scenario IDs, build, locale, counts, failures and a redacted decision reference. Reject unresolved differences. Remove disposable fixtures only after reconciliation.

| Integrated case | Exercise | Expected outcome |
| --- | --- | --- |
| T14 | Run every [role and scope](../../docs/master/AUTHORIZATION_MATRIX.md) pairing against list, detail, write, nested file, background job and audit. | All applicable grants pass, every other attempt denied including missing context, stale grants, aggregate leakage and connection reuse. |
| T24 | Sustain forecast peak, spike 2×, disable a connector and disconnect a practice. | Core latency and error gates pass at target, unrelated tenants remain functional, no further sync after disconnect. |

Use fixtures for integrations outside this slice. Keep their full acceptance pending until explicitly enabled.
