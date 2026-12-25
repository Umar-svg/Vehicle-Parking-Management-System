<#
.SYNOPSIS
    Cleanly stops the VPMS remote access backend, frontend, and Cloudflare Quick Tunnel
    started by scripts/start-remote-access.ps1.
#>
[CmdletBinding()]
param(
    [switch]$Quiet
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$pidFile  = Join-Path $repoRoot ".remote-access.pids.json"

if (-not (Test-Path $pidFile)) {
    if (-not $Quiet) { Write-Host "No active remote-access PID file found." -ForegroundColor Yellow }
    exit 0
}

$state = Get-Content $pidFile -Raw | ConvertFrom-Json
foreach ($name in @("tunnel_pid", "frontend_pid", "backend_pid")) {
    $pidVal = $state.$name
    if ($pidVal) {
        $p = Get-Process -Id $pidVal -ErrorAction SilentlyContinue
        if ($p) {
            Stop-Process -Id $pidVal -Force -ErrorAction SilentlyContinue
            if (-not $Quiet) { Write-Host "Stopped $name (PID $pidVal)." -ForegroundColor Cyan }
        }
    }
}

Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
if (-not $Quiet) { Write-Host "VPMS remote access stopped." -ForegroundColor Green }
