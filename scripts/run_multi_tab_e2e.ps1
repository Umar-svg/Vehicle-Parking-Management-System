<#
.SYNOPSIS
    Runs the 3-tab single-browser multi-role session isolation & live sync E2E test
    strictly against the isolated vpms_test_db database.
#>
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $repoRoot "backend"
$frontendDir = Join-Path $repoRoot "frontend"
$envFile = Join-Path $repoRoot ".env"
$pythonExe = Join-Path $backendDir ".venv\Scripts\python.exe"

$fnmNode = Join-Path $env:APPDATA "fnm\node-versions\v24.24.0\installation"
if (Test-Path $fnmNode) { $env:PATH = "$fnmNode;$env:PATH" }

Get-Content $envFile | ForEach-Object {
    if ($_ -match '^\s*([^#=]+?)\s*=\s*(.*)$') {
        Set-Item -Path "Env:$($matches[1].Trim())" -Value $matches[2].Trim()
    }
}

$env:DB_NAME = $env:TEST_DB_NAME
$env:DB_USER = $env:TEST_DB_USER
$env:DB_PASSWORD = $env:TEST_DB_PASSWORD
$env:DB_HOST = $env:TEST_DB_HOST
$env:DB_PORT = $env:TEST_DB_PORT
$env:E2E_ADMIN_PASSWORD = $env:ADMIN_SEED_PASSWORD
$env:E2E_DEMO_PASSWORD = $env:DEMO_SEED_PASSWORD

# Reset & seed vpms_test_db cleanly
& $pythonExe -c "import sys; sys.path.insert(0, r'$backendDir'); from app.database import engine; from sqlalchemy import text; exec('''with engine.begin() as conn:\n conn.execute(text('SET FOREIGN_KEY_CHECKS=0'))\n for t in ('notifications','live_claims','payments','parking_tickets','parking_sessions','reservations','attendant_areas','parking_slots','parking_rates','parking_areas','vehicles','user_sessions','settings','users'):\n  conn.execute(text(f'DELETE FROM {t}'))\n conn.execute(text('SET FOREIGN_KEY_CHECKS=1'))''')"
& $pythonExe (Join-Path $backendDir "scripts\seed_demo.py")

$apiPort = 8019
$webPort = 4179
$env:VITE_API_TARGET = "http://127.0.0.1:$apiPort"
$env:E2E_BASE_URL = "http://localhost:$webPort"

$apiProc = Start-Process -FilePath (Join-Path $backendDir ".venv\Scripts\uvicorn.exe") `
    -ArgumentList "app.main:app","--host","127.0.0.1","--port","$apiPort" `
    -WorkingDirectory $backendDir -WindowStyle Hidden -PassThru

$npmCmd = (Get-Command npm.cmd -ErrorAction Stop).Source
$webProc = Start-Process -FilePath $npmCmd `
    -ArgumentList "run","preview","--","--port","$webPort","--strictPort" `
    -WorkingDirectory $frontendDir -WindowStyle Hidden -PassThru

try {
    $ready = $false
    for ($i = 0; $i -lt 40; $i++) {
        Start-Sleep -Milliseconds 500
        try {
            $h = Invoke-RestMethod -Uri "http://127.0.0.1:$apiPort/api/health" -TimeoutSec 2
            $w = Invoke-WebRequest -Uri "http://localhost:$webPort/" -UseBasicParsing -TimeoutSec 2
            if ($h.status -eq "ok" -and $w.StatusCode -eq 200) { $ready = $true; break }
        } catch {}
    }
    if (-not $ready) { throw "Test backend/frontend did not become ready." }

    Push-Location $frontendDir
    & node "e2e\test_multi_tab_roles.mjs"
    if ($LASTEXITCODE -ne 0) { throw "Multi-tab E2E failed." }
    Pop-Location
} finally {
    if ($webProc -and -not $webProc.HasExited) { Stop-Process -Id $webProc.Id -Force -ErrorAction SilentlyContinue }
    if ($apiProc -and -not $apiProc.HasExited) { Stop-Process -Id $apiProc.Id -Force -ErrorAction SilentlyContinue }
}
