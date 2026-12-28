# Feature 004 isolated PostgreSQL 16 test harness

Feature 004 (`feature/004-manage-workplace-grants`) verifies workplace invitations, bounded role grants, independent fresh-MFA approval, concurrent acceptance races (`SC-002`), final-owner protection, second-replica revocation checkpoints (`T09`), permission matrix boundaries (`T14`, `T21`), and verified staff-cookie compatibility with the Feature 001 directory projection.

## Suites and disposable PostgreSQL 16 targets

| Suite | Target container / network | Credential mount (read-only) |
| --- | --- | --- |
| `tests/manage_workplace_grants` (excluding `test_identity_compatibility.py`) | `caredesk-003-pg` on internal network `caredesk-003-tests` | `.worktrees/003/.pytest-tmp-003-db/password` → `/workspace/.pytest-tmp-003-db/password:ro` |
| `tests/manage_workplace_grants/test_identity_compatibility.py` | `caredesk-001-pg` on internal network `caredesk-001-tests` | `.pytest-tmp-001-db/password` → `/workspace/.pytest-tmp-001-db/password:ro` |

Each test allocates an isolated per-test schema (`identity_<hex32>` or `workplace_<hex32>`) with non-owner `migrate_<hex32>` and `runtime_<hex32>` roles (`NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS`), upgrades to `003_workplace_grants`, enforces forced PostgreSQL RLS, and drops the schema and roles on teardown.

## Run commands

From repository root (or adapt `$wt004` when running from `.worktrees/004`):

```powershell
$wt004 = (Resolve-Path ".worktrees/004").Path
$pw003 = (Resolve-Path ".worktrees/003/.pytest-tmp-003-db/password").Path
$pw001 = (Resolve-Path ".pytest-tmp-001-db/password").Path

# Core workplace grants, races, matrix, withdrawal, handoffs and migration suite
docker run --rm --network caredesk-003-tests `
  -v "${wt004}:/workspace" `
  -v "${pw003}:/workspace/.pytest-tmp-003-db/password:ro" `
  -w /workspace -e PYTHON_DOTENV_DISABLED=1 `
  caredesk-001-test-runner pytest -v -o cache_dir=/tmp/pytest_cache `
  tests/manage_workplace_grants --ignore=tests/manage_workplace_grants/test_identity_compatibility.py

# Staff cookie + legacy bearer directory compatibility suite
docker run --rm --network caredesk-001-tests `
  -v "${wt004}:/workspace" `
  -v "${pw001}:/workspace/.pytest-tmp-001-db/password:ro" `
  -w /workspace -e PYTHON_DOTENV_DISABLED=1 `
  caredesk-001-test-runner pytest -v -o cache_dir=/tmp/pytest_cache `
  tests/manage_workplace_grants/test_identity_compatibility.py
```
