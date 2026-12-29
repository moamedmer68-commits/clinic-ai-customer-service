# Feature 001 tests

Use Python 3.12 and install `requirements-test.txt`. The existing runtime pins
SQLAlchemy 2.0.38 and psycopg 3.2.5. Alembic 1.14.1 is a test and migration tool
and remains outside the runtime manifest.

Run tenancy migrations and tests only on a disposable PostgreSQL 16 instance
containing synthetic data. Use separate migration and restricted runtime roles,
and keep the test service isolated from external systems.

## Disposable Docker environment

Run from the repository root in PowerShell. Use the working local Linux Docker
context (typically `desktop-linux` on Docker Desktop). The server and test
runner share an internal-only network. A Windows-host connection is unnecessary.

```powershell
$dbScratch = Join-Path (Get-Location) '.pytest-tmp-001-db'
New-Item -ItemType Directory -Path $dbScratch -ErrorAction Stop | Out-Null
$env:POSTGRES_PASSWORD = [guid]::NewGuid().ToString('N')
Set-Content -LiteralPath (Join-Path $dbScratch 'password') -Value $env:POSTGRES_PASSWORD -NoNewline
docker --context desktop-linux network create --internal caredesk-001-tests
docker --context desktop-linux run -d --name caredesk-001-pg --network caredesk-001-tests -e POSTGRES_PASSWORD -e POSTGRES_USER=caredesk_001_harness -e POSTGRES_DB=caredesk_001_test postgres:16
Remove-Item Env:POSTGRES_PASSWORD
docker --context desktop-linux exec caredesk-001-pg pg_isready -U caredesk_001_harness -d caredesk_001_test
```

Build the runner before starting tests. Its build context contains only dependency
manifests and its temporary Dockerfile. Network access is required for this build.

```powershell
$runnerScratch = Join-Path (Get-Location) '.pytest-tmp-001-runner'
New-Item -ItemType Directory -Path $runnerScratch -Force | Out-Null
Copy-Item -LiteralPath requirements-test.txt,requirements-runtime.txt -Destination $runnerScratch
@(
    'FROM python:3.12-slim'
    'WORKDIR /src'
    'COPY requirements-runtime.txt requirements-test.txt /tmp/'
    'RUN pip install --no-cache-dir -r /tmp/requirements-test.txt'
    'ENV PYTHONDONTWRITEBYTECODE=1'
) | Set-Content -Encoding ascii (Join-Path $runnerScratch 'Dockerfile')
docker --context desktop-linux build -t caredesk-001-test-runner $runnerScratch
$testSource = (Resolve-Path tests/tenancy).Path
docker --context desktop-linux run --rm --network caredesk-001-tests --mount "type=bind,source=$testSource,target=/src/tests/tenancy,readonly" --mount "type=bind,source=$dbScratch,target=/src/.pytest-tmp-001-db,readonly" caredesk-001-test-runner python -m pytest -q -p no:cacheprovider tests/tenancy/test_harness.py
```

The harness connects to the dedicated hostname, port, database and bootstrap user
only. Each test creates its own schema and disposable roles. It drops only those
fixture objects at teardown.

Run the complete Feature 001 suite on the same network. Mount selected source
and the generated password only. The runner does not receive the workspace
`.env` or existing application databases.

```powershell
$sourcePaths = @(
    'tests/tenancy', 'clinic_platform', 'migrations', 'support', 'utils',
    'patient_accounts.py', 'security_controls.py', 'main.py', 'agent.py',
    'data_models', 'toolkit', 'knowledge_base.py', 'prompt_library', '.pytest-tmp-001-db'
)
$mountArgs = foreach ($item in $sourcePaths) {
    $path = (Resolve-Path -LiteralPath $item).Path
    '--mount'
    "type=bind,source=$path,target=/src/$item,readonly"
}
docker --context desktop-linux run --rm --network caredesk-001-tests @mountArgs caredesk-001-test-runner python -m pytest -q -s -p no:cacheprovider tests/tenancy
```

The application registers the two reads only with `WORKPLACE_DIRECTORY_ENABLED=true`.
The HTTP fixture supplies `WORKPLACE_DATABASE_URL` for the restricted role,
`WORKPLACE_DATABASE_SCHEMA` for the disposable schema and a temporary
`WORKPLACE_CURSOR_KEY` of at least 32 bytes. It points legacy staff authentication
at the synthetic legacy tables. The fixture runs Alembic upgrade and downgrade with
a dedicated migration role. Application startup runs no workplace migration.
