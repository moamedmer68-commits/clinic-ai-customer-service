# Feature 006 isolated PostgreSQL 16 test harness

Feature 006 (`feature/006-verify-clinic-directory`) verifies draft clinic applications, private evidence file quarantine (`quarantine → scanned → accepted | rejected`), independent fresh-MFA super-admin verification decisions, branch-revision evidence manifests, namesake doctor distinction (`T01`), multi-practice offerings and immutable EGP pricing (`US2`, `T02`, `T13`), X31 schedule import quarantine, X32 clinic isolation kill switches, licence expiry cache invalidation, and authorised staff continuity lists (`US3`).

## Disposable PostgreSQL 16 target

- **Container**: `caredesk-003-pg` on internal-only Docker network `caredesk-003-tests` (zero published ports, `-c caredesk.env=synthetic-003`).
- **Bootstrap password**: gitignored `.pytest-tmp-003-db/password`.
- Each test allocates an isolated `identity_<hex32>` schema with non-owner `migrate_<hex32>` and `runtime_<hex32>` roles (`NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS`), upgrades to `004_verify_clinic_directory`, enforces forced PostgreSQL 16 RLS on all 15 new tables, and drops the schema and roles on teardown.

## Run command

From repository root:

```powershell
$root = (Get-Location).Path
docker run --rm --network caredesk-003-tests `
  -v "${root}:/workspace" -w /workspace -e PYTHON_DOTENV_DISABLED=1 `
  caredesk-001-test-runner pytest -v -o cache_dir=/tmp/pytest_cache tests/verify_clinic_directory
```
