<#
.SYNOPSIS
    Starts both the FastAPI backend (localhost:8000) and Vite frontend (localhost:5173)
    in separate PowerShell windows on Windows.
#>
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$fnmNode = Join-Path $env:APPDATA "fnm\node-versions\v24.24.0\installation"

$backendCmd = "Set-Location '$repoRoot\backend'; & '.\.venv\Scripts\uvicorn.exe' app.main:app --host 127.0.0.1 --port 8000 --reload"
$frontendCmd = "if (Test-Path '$fnmNode') { `$env:PATH = '$fnmNode;' + `$env:PATH }; Set-Location '$repoRoot\frontend'; npm run dev"

Write-Host "Starting VPMS Backend on http://localhost:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", $backendCmd

Write-Host "Starting VPMS Frontend on http://localhost:5173 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", $frontendCmd

Write-Host "Open http://localhost:5173 in Chrome or Edge." -ForegroundColor Green
