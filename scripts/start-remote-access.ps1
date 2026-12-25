<#
.SYNOPSIS
    Starts the VPMS Backend (127.0.0.1:8000), Vite Frontend (localhost:5173 with /api proxy),
    and a Cloudflare Quick Tunnel exposing a single temporary HTTPS URL for remote teammates.

.DESCRIPTION
    - Reuses already-running local VPMS backend (8000) / frontend (5173) if healthy, or starts them automatically.
    - Keeps MySQL strictly on 127.0.0.1:3306 and FastAPI on 127.0.0.1:8000 (never exposed directly).
    - Preserves all authentication, RBAC, CSRF, and Secure/HttpOnly/SameSite cookie protections.
    - Downloads official cloudflared-windows-amd64.exe into tools/cloudflared.exe if not installed.
    - Prints the live https://*.trycloudflare.com URL and writes process IDs to .remote-access.pids.json
      so scripts/stop-remote-access.ps1 can cleanly stop remote access later.
#>
[CmdletBinding()]
param(
    [switch]$SkipBuild,
    [switch]$UseDevServer
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot    = Split-Path -Parent $PSScriptRoot
$backendDir  = Join-Path $repoRoot "backend"
$frontendDir = Join-Path $repoRoot "frontend"
$toolsDir    = Join-Path $repoRoot "tools"
$logsDir     = Join-Path $repoRoot "logs"
$pidFile     = Join-Path $repoRoot ".remote-access.pids.json"

New-Item -ItemType Directory -Force -Path $toolsDir | Out-Null
New-Item -ItemType Directory -Force -Path $logsDir | Out-Null

# Locate Node.js (fnm or PATH)
$fnmNode = Join-Path $env:APPDATA "fnm\node-versions\v24.24.0\installation"
if (Test-Path $fnmNode) { $env:PATH = "$fnmNode;$env:PATH" }
$nodeExe = (Get-Command node -ErrorAction Stop).Source

# Locate or download cloudflared
$cfExe = $null
$cfGlobal = Get-Command cloudflared -ErrorAction SilentlyContinue
if ($cfGlobal) {
    $cfExe = $cfGlobal.Source
} elseif (Test-Path (Join-Path $toolsDir "cloudflared.exe")) {
    $cfExe = Join-Path $toolsDir "cloudflared.exe"
} else {
    $cfExe = Join-Path $toolsDir "cloudflared.exe"
    Write-Host "Downloading official cloudflared binary to $cfExe ..." -ForegroundColor Cyan
    & curl.exe -fSL --retry 3 -o $cfExe "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
    if ($LASTEXITCODE -ne 0) { throw "Failed to download cloudflared." }
}

# Stop any previously tracked remote-access processes first
$stopScript = Join-Path $PSScriptRoot "stop-remote-access.ps1"
if (Test-Path $pidFile) {
    & $stopScript -Quiet
}

$backendOut  = Join-Path $logsDir "remote-backend.out.log"
$backendErr  = Join-Path $logsDir "remote-backend.err.log"
$frontendOut = Join-Path $logsDir "remote-frontend.out.log"
$frontendErr = Join-Path $logsDir "remote-frontend.err.log"
$tunnelOut   = Join-Path $logsDir "remote-tunnel.out.log"
$tunnelErr   = Join-Path $logsDir "remote-tunnel.err.log"

function Test-BackendUp {
    try {
        $h = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health" -TimeoutSec 2
        return ($h.status -eq "ok")
    } catch { return $false }
}

function Test-FrontendUp {
    try {
        $f = Invoke-WebRequest -Uri "http://localhost:5173/" -UseBasicParsing -TimeoutSec 2
        return ($f.StatusCode -eq 200)
    } catch { return $false }
}

$backendPid = $null
$frontendPid = $null

if (Test-BackendUp) {
    Write-Host "Reusing already-running FastAPI backend on http://127.0.0.1:8000." -ForegroundColor Gray
} else {
    Remove-Item $backendOut,$backendErr -ErrorAction SilentlyContinue
    $uvExe = Join-Path $backendDir ".venv\Scripts\uvicorn.exe"
    if (-not (Test-Path $uvExe)) { throw "Backend venv uvicorn not found at $uvExe." }
    Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
    $bp = Start-Process -FilePath $uvExe `
        -ArgumentList "app.main:app","--host","127.0.0.1","--port","8000" `
        -WorkingDirectory $backendDir `
        -RedirectStandardOutput $backendOut `
        -RedirectStandardError $backendErr `
        -WindowStyle Hidden -PassThru
    $backendPid = $bp.Id
}

if (Test-FrontendUp) {
    Write-Host "Reusing already-running Vite frontend on http://localhost:5173." -ForegroundColor Gray
} else {
    if (-not $UseDevServer -and -not $SkipBuild) {
        Write-Host "Building frontend production bundle..." -ForegroundColor Cyan
        Push-Location $frontendDir
        try {
            & npm run build
            if ($LASTEXITCODE -ne 0) { throw "Frontend build failed." }
        } finally {
            Pop-Location
        }
    }
    Remove-Item $frontendOut,$frontendErr -ErrorAction SilentlyContinue
    $viteBin = Join-Path $frontendDir "node_modules\vite\bin\vite.js"
    $viteArgs = if ($UseDevServer) {
        @("`"$viteBin`"", "--host", "localhost", "--port", "5173", "--strictPort")
    } else {
        @("`"$viteBin`"", "preview", "--host", "localhost", "--port", "5173", "--strictPort")
    }
    Write-Host "Starting Vite frontend on http://localhost:5173 ..." -ForegroundColor Cyan
    $fp = Start-Process -FilePath $nodeExe `
        -ArgumentList $viteArgs `
        -WorkingDirectory $frontendDir `
        -RedirectStandardOutput $frontendOut `
        -RedirectStandardError $frontendErr `
        -WindowStyle Hidden -PassThru
    $frontendPid = $fp.Id
}

# Wait until both backend and frontend are responsive
$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    if ((Test-BackendUp) -and (Test-FrontendUp)) {
        $ready = $true
        break
    }
    Start-Sleep -Milliseconds 500
}
if (-not $ready) {
    throw "Backend or Frontend failed to become ready. Check logs/remote-*.err.log."
}

Remove-Item $tunnelOut,$tunnelErr -ErrorAction SilentlyContinue
Write-Host "Starting Cloudflare Quick Tunnel (HTTP/2) -> http://localhost:5173 ..." -ForegroundColor Cyan
$tunnelProc = Start-Process -FilePath $cfExe `
    -ArgumentList "tunnel","--no-autoupdate","--protocol","http2","--url","http://localhost:5173" `
    -WorkingDirectory $repoRoot `
    -RedirectStandardOutput $tunnelOut `
    -RedirectStandardError $tunnelErr `
    -WindowStyle Hidden -PassThru

$publicUrl = $null
$registered = $false
for ($i = 0; $i -lt 80; $i++) {
    Start-Sleep -Milliseconds 500
    $combined = ""
    if (Test-Path $tunnelErr) { $combined += (Get-Content $tunnelErr -Raw -ErrorAction SilentlyContinue) }
    if (Test-Path $tunnelOut) { $combined += (Get-Content $tunnelOut -Raw -ErrorAction SilentlyContinue) }
    if (-not $publicUrl -and $combined -match "(https://[a-z0-9-]+\.trycloudflare\.com)") {
        $publicUrl = $matches[1]
    }
    if ($publicUrl -and $combined -match "Registered tunnel connection") {
        $registered = $true
        break
    }
    if ($tunnelProc.HasExited) {
        throw "cloudflared exited unexpectedly. Check $tunnelErr."
    }
}

if (-not $publicUrl -or -not $registered) {
    throw "Timed out waiting for Cloudflare Quick Tunnel registration. Check $tunnelErr."
}

$state = @{
    started_at_utc = (Get-Date).ToUniversalTime().ToString("o")
    public_url     = $publicUrl
    backend_pid    = $backendPid
    frontend_pid   = $frontendPid
    tunnel_pid     = $tunnelProc.Id
}
$state | ConvertTo-Json | Set-Content -Path $pidFile -Encoding UTF8

Write-Host ""
Write-Host "==========================================================" -ForegroundColor Green
Write-Host " VPMS Remote Access is LIVE!" -ForegroundColor Green
Write-Host " Public HTTPS URL: $publicUrl" -ForegroundColor Yellow
Write-Host " Local URL:        http://localhost:5173"
Write-Host " Stop command:     .\scripts\stop-remote-access.ps1"
Write-Host "==========================================================" -ForegroundColor Green
