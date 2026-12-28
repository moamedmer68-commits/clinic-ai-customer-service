# Feature 003 isolated PostgreSQL 16 test harness

Feature 003 (`feature/003-secure-account-lifecycle`) exercises account registration, audience-bound sessions, concurrent recovery, optional patient MFA, mandatory privileged step-up and forced PostgreSQL 16 RLS against a dedicated disposable container (`caredesk-003-pg`) on an internal-only Docker network (`caredesk-003-tests`) with zero published ports.

## Start isolated PostgreSQL 16 target

From `.worktrees/003`:

```powershell
New-Item -ItemType Directory -Force -Path .pytest-tmp-003-db | Out-Null
$bytes = New-Object byte[] 16
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$pw = -join ($bytes | ForEach-Object { $_.ToString("x2") })
[IO.File]::WriteAllText((Resolve-Path .pytest-tmp-003-db).Path + "\password", $pw)
docker network create --internal caredesk-003-tests
docker run -d --name caredesk-003-pg --network caredesk-003-tests `
  -e POSTGRES_USER=caredesk_003_harness `
  -e POSTGRES_DB=caredesk_003_test `
  -e POSTGRES_PASSWORD=$pw `
  postgres:16 -c caredesk.env=synthetic-003
```

## Run Feature 003 test suite

```powershell
docker run --rm --network caredesk-003-tests `
  -v "${PWD}:/workspace" -w /workspace -e PYTHON_DOTENV_DISABLED=1 `
  caredesk-001-test-runner pytest -q -o cache_dir=/tmp/pytest_cache tests/secure_account_lifecycle
```

Each test allocates an isolated `identity_<hex32>` schema with separate non-owner `migrate_<hex32>` and `runtime_<hex32>` roles (`NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS`) and drops them cleanly during teardown.
