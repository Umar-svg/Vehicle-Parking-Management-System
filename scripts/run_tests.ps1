<#
.SYNOPSIS
    Runs the backend pytest test suite strictly against vpms_test_db.
#>
[CmdletBinding()]
param(
    [string[]]$PytestArgs = @("-v")
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $repoRoot "backend"
$pytestExe = Join-Path $backendDir ".venv\Scripts\pytest.exe"

Push-Location $backendDir
try {
    & $pytestExe @PytestArgs
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
