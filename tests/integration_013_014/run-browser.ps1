$ErrorActionPreference = 'Stop'
$caredeskRepo = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$caredeskRun = Join-Path $caredeskRepo ('frontend/test-results/reception-fixture-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $caredeskRun | Out-Null
$caredeskContainer = docker run -d --pull=never --network caredesk-003-tests `
    --mount "type=bind,source=$caredeskRepo,target=/work,readonly" `
    --mount "type=bind,source=$caredeskRun,target=/fixture" -w /work `
    -e PYTHON_DOTENV_DISABLED=1 -e PYTHONDONTWRITEBYTECODE=1 `
    -e CHECKPOINT_DB_PATH=/tmp/session.sqlite3 -e HANDOFF_DB_PATH=/tmp/handoff.sqlite3 `
    -e CAREDESK_RECEPTION_RUN_DIR=/fixture -e CAREDESK_RECEPTION_BROWSER_ORIGIN=http://127.0.0.1:5234 `
    caredesk-001-test-runner:latest python -m pytest -q -p no:cacheprovider tests/integration_013_014/serve_browser.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$caredeskPreviousContainer = $env:CAREDESK_RECEPTION_CONTAINER
$caredeskPreviousRun = $env:CAREDESK_RECEPTION_RUN_DIR
$caredeskPreviousEdge = $env:CAREDESK_SHELL_EDGE
try {
    $caredeskCredential = Join-Path $caredeskRun 'synthetic-session.json'
    $caredeskDeadline = [DateTime]::UtcNow.AddSeconds(30)
    while (!(Test-Path -LiteralPath $caredeskCredential) -and [DateTime]::UtcNow -lt $caredeskDeadline) {
        Start-Sleep -Milliseconds 250
    }
    if (!(Test-Path -LiteralPath $caredeskCredential)) { docker logs $caredeskContainer; throw 'Synthetic browser fixture did not start' }

    $env:CAREDESK_RECEPTION_CONTAINER = $caredeskContainer
    $env:CAREDESK_RECEPTION_RUN_DIR = $caredeskRun
    $env:CAREDESK_SHELL_EDGE = '1'
    Push-Location (Join-Path $caredeskRepo 'frontend')
    try {
        node node_modules/@playwright/test/cli.js test --config=playwright.reception-integration.config.ts --forbid-only
        $caredeskBrowserExit = $LASTEXITCODE
    } finally {
        Pop-Location
    }
    if ($caredeskBrowserExit -ne 0) { exit $caredeskBrowserExit }

    $caredeskFixtureExit = docker wait $caredeskContainer
    if ($LASTEXITCODE -ne 0 -or $caredeskFixtureExit -ne '0') { throw 'The fixture did not exit successfully' }
} finally {
    $env:CAREDESK_RECEPTION_CONTAINER = $caredeskPreviousContainer
    $env:CAREDESK_RECEPTION_RUN_DIR = $caredeskPreviousRun
    $env:CAREDESK_SHELL_EDGE = $caredeskPreviousEdge
    if (docker ps -q --filter "id=$caredeskContainer") { docker stop $caredeskContainer | Out-Null }
    docker rm $caredeskContainer | Out-Null
    foreach ($caredeskFile in @($caredeskCredential, (Join-Path $caredeskRun 'synthetic-session.tmp'))) {
        if (Test-Path -LiteralPath $caredeskFile) { Remove-Item -LiteralPath $caredeskFile }
    }
}
