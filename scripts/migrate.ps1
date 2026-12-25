<#
.SYNOPSIS
    Runs Alembic database migrations against vpms_db (default) or vpms_test_db (-TestDb).
#>
[CmdletBinding()]
param(
    [switch]$TestDb
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $repoRoot "backend"
$alembicExe = Join-Path $backendDir ".venv\Scripts\alembic.exe"

if (-not (Test-Path (Join-Path $repoRoot ".env"))) {
    throw "Missing .env file in project root. Run scripts/setup_mysql_user.ps1 or copy .env.example to .env first."
}

Push-Location $backendDir
try {
    if ($TestDb) {
        $env:VPMS_USE_TEST_DB = "1"
        Write-Host "Running Alembic migrations against TEST database (vpms_test_db)..." -ForegroundColor Cyan
    } else {
        Remove-Item Env:VPMS_USE_TEST_DB -ErrorAction SilentlyContinue
        Write-Host "Running Alembic migrations against DEVELOPMENT database (vpms_db)..." -ForegroundColor Cyan
    }
    & $alembicExe upgrade head
    if ($LASTEXITCODE -ne 0) { throw "Alembic migration failed." }
    Write-Host "Migrations complete." -ForegroundColor Green
}
finally {
    Remove-Item Env:VPMS_USE_TEST_DB -ErrorAction SilentlyContinue
    Pop-Location
}
