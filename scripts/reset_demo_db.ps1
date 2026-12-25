<#
.SYNOPSIS
    Resets disposable demo data in vpms_db and re-seeds the 5-minute demo dataset
    (including the reproducible 90-minute PKR 200 scenario). Requires -ConfirmReset.
#>
[CmdletBinding()]
param(
    [switch]$ConfirmReset,
    [switch]$With90MinScenario
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not $ConfirmReset) {
    Write-Host "Pass -ConfirmReset to reset disposable development data in vpms_db and re-seed." -ForegroundColor Yellow
    exit 1
}

$repoRoot = Split-Path -Parent $PSScriptRoot
$pyExe = Join-Path $repoRoot "backend\.venv\Scripts\python.exe"

$code = @'
from sqlalchemy import text
from app.database import SessionLocal
tables = [
    'notifications','live_claims','payments','parking_tickets','parking_sessions',
    'reservations','attendant_areas','parking_slots','parking_rates','parking_areas',
    'vehicles','user_sessions','settings','users'
]
with SessionLocal() as db:
    db.execute(text('SET FOREIGN_KEY_CHECKS = 0'))
    for t in tables:
        db.execute(text(f'TRUNCATE TABLE `{t}`'))
    db.execute(text('SET FOREIGN_KEY_CHECKS = 1'))
    db.commit()
print('Truncated disposable tables in vpms_db.')
'@

Push-Location (Join-Path $repoRoot "backend")
try {
    & $pyExe -c $code
    if ($LASTEXITCODE -ne 0) { throw "Reset failed." }
    if ($With90MinScenario) {
        & $pyExe "scripts\seed_demo.py" --with-90min-scenario
    } else {
        & $pyExe "scripts\seed_demo.py"
    }
    if ($LASTEXITCODE -ne 0) { throw "Seed failed." }
}
finally {
    Pop-Location
}
