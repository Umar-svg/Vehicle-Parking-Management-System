<#
.SYNOPSIS
    Starts the FastAPI backend server on localhost:8000 (configurable via .env APP_PORT).
#>
[CmdletBinding()]
param(
    [switch]$Reload
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $repoRoot "backend"
$uvicornExe = Join-Path $backendDir ".venv\Scripts\uvicorn.exe"

Push-Location $backendDir
try {
    $argsList = @("app.main:app", "--host", "127.0.0.1", "--port", "8000")
    if ($Reload) { $argsList += "--reload" }
    & $uvicornExe @argsList
}
finally {
    Pop-Location
}
