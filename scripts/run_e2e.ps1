<#
.SYNOPSIS
    Runs real browser E2E tests in both Google Chrome and Microsoft Edge (360px & 1280px)
    against temporary FastAPI + Vite instances backed strictly by vpms_test_db.
#>
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $repoRoot "backend"
$frontendDir = Join-Path $repoRoot "frontend"
$pyExe = Join-Path $backendDir ".venv\Scripts\python.exe"
$uvExe = Join-Path $backendDir ".venv\Scripts\uvicorn.exe"
$fnmNode = Join-Path $env:APPDATA "fnm\node-versions\v24.24.0\installation"
if (Test-Path $fnmNode) { $env:PATH = "$fnmNode;$env:PATH" }

# Read test DB & seed passwords from .env privately
$cfg = @{}
foreach ($line in Get-Content (Join-Path $repoRoot ".env")) {
    $t = $line.Trim()
    if (-not $t -or $t.StartsWith("#")) { continue }
    $i = $t.IndexOf("=")
    if ($i -gt 0) { $cfg[$t.Substring(0, $i).Trim()] = $t.Substring($i + 1).Trim() }
}

if ($cfg["TEST_DB_NAME"] -eq $cfg["DB_NAME"]) {
    throw "SAFETY ABORT: TEST_DB_NAME must not equal DB_NAME."
}

$env:DB_NAME = $cfg["TEST_DB_NAME"]
$env:DB_USER = $cfg["TEST_DB_USER"]
$env:DB_PASSWORD = $cfg["TEST_DB_PASSWORD"]
$env:DB_HOST = $cfg["TEST_DB_HOST"]
$env:DB_PORT = $cfg["TEST_DB_PORT"]

$truncCode = @'
from sqlalchemy import text
from app.database import SessionLocal
tbls = [
    'notifications','live_claims','payments','parking_tickets','parking_sessions',
    'reservations','attendant_areas','parking_slots','parking_rates','parking_areas',
    'vehicles','user_sessions','settings','users'
]
with SessionLocal() as db:
    db.execute(text('SET FOREIGN_KEY_CHECKS = 0'))
    for t in tbls:
        db.execute(text(f'TRUNCATE TABLE `{t}`'))
    db.execute(text('SET FOREIGN_KEY_CHECKS = 1'))
    db.commit()
'@

# Reset & seed vpms_test_db cleanly
Push-Location $backendDir
try {
    & $pyExe -c $truncCode
    if ($LASTEXITCODE -ne 0) { throw "Failed truncating vpms_test_db." }
    & $pyExe "scripts\seed_demo.py"
    if ($LASTEXITCODE -ne 0) { throw "Failed seeding vpms_test_db." }
}
finally {
    Pop-Location
}

$env:VITE_API_TARGET = "http://127.0.0.1:8017"
$env:E2E_BASE_URL = "http://localhost:5174"
$env:E2E_ADMIN_PASSWORD = $cfg["ADMIN_SEED_PASSWORD"]
$env:E2E_DEMO_PASSWORD = $cfg["DEMO_SEED_PASSWORD"]

$uvProc = $null
$viteProc = $null
try {
    $nodeExe = (Get-Command node).Source
    $viteScript = Join-Path $frontendDir "node_modules\vite\bin\vite.js"
    $uvProc = Start-Process -FilePath $uvExe -ArgumentList "app.main:app","--host","127.0.0.1","--port","8017" -WorkingDirectory $backendDir -PassThru -WindowStyle Hidden
    $viteProc = Start-Process -FilePath $nodeExe -ArgumentList "`"$viteScript`"","--host","localhost","--port","5174","--strictPort" -WorkingDirectory $frontendDir -PassThru -WindowStyle Hidden

    Start-Sleep -Seconds 3
    Push-Location $frontendDir
    try {
        node "e2e\run_e2e.mjs"
        if ($LASTEXITCODE -ne 0) { throw "Browser E2E tests failed." }
    }
    finally {
        Pop-Location
    }
}
finally {
    if ($uvProc -and -not $uvProc.HasExited) { Stop-Process -Id $uvProc.Id -Force -ErrorAction SilentlyContinue }
    if ($viteProc -and -not $viteProc.HasExited) { Stop-Process -Id $viteProc.Id -Force -ErrorAction SilentlyContinue }
}
