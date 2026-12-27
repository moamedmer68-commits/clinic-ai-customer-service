# Legacy migration rehearsal setup

Feature 002 is an offline synthetic PostgreSQL 16 rehearsal. The current checkout has fixture definitions and a task plan. Execute migration, preview and recovery after their tasks exist and the [entry gates](../../specs/002-migrate-legacy-stores/SESSION_HANDOFF.md#readiness-and-compatibility) are recorded.

## Tools and design discovery

Use Python 3.12. Install `requirements-test.txt` into a local virtual environment, which includes Alembic 1.14.1 and the existing runtime pins SQLAlchemy 2.0.38 and psycopg 3.2.5. Acquire dependencies and PostgreSQL 16 before running the offline exercise. Run from the Feature 002 Git worktree root.

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = 'specs/002-migrate-legacy-stores'
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
& .venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --json --require-spec --require-tasks --include-tasks
```

In the current shared worktree, use `../../.venv/Scripts/python.exe` if there is no local environment. The discovery command is offline and verifies design prerequisites only. The dedicated migration test directory is `tests/migrate_legacy_stores/`. Run its tests when the fail-first suites have been added and only against the isolated target described below. Exact preview/apply commands belong to T013 and T028.

## Inputs and environment

- Materialize sources explicitly from [`rehearsal_cases.json`](../../tests/migrate_legacy_stores/fixtures/rehearsal_cases.json). Its mappings and outcomes are unsigned examples. A separately approved synthetic manifest identifies each actual exercise input, window, zone, authority, digest, clinic, branch and revision. Keep CSV original strings and source keys. Create the SQLite snapshot with its backup API, use read-only SQLite connections and use a consistent read-only transaction for the optional legacy PostgreSQL source. Include only the chosen authoritative backend for each synthetic domain and window.
- Create staging and evidence under `dev/test-artifacts/pytest/`, which Git already ignores, on a volume with encryption at rest and access restricted to the rehearsal users. Keep read-only originals, isolated restore outputs and redacted reports separate. Exclude real environment files, runtime data, session material, secrets and provider credentials from both the runner and Git. Supply the runner with only explicit input paths and generated test credentials. Leave dotenv loading off.
- Use a dedicated internal-only test network and disposable PostgreSQL 16 target with no published ports. Give the target a dedicated database identity distinct from `caredesk_001_test`, isolated schema and test-only roles. The migration owner applies reviewed Alembic revisions. Constrained import and non-owner result roles have no bypass or owner membership. Use separate protected audit writes. Existing application startup carries no migration privileges or rehearsal wiring.
- Before rehearsal, check database name, engine version, current schema, role flags and grants, the absence of production DSNs and failed external egress. Confirm cross-tenant query denial and tidy connection context under the actual non-owner role. Default to protected preview before apply, and confirm there is no outbound delivery. A worktree or database name alone provides no network or authorization isolation.
- Keep fresh target and restore destinations independent. The [validation guide](../../specs/002-migrate-legacy-stores/quickstart.md) describes the replay, occupied-exception and restore scenarios. Retain redacted ledger totals, scope, failures and skips. Keep the existing readers and writers untouched while exercising synthetic adapters.
