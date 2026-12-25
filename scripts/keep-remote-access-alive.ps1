<#
.SYNOPSIS
    Runs VPMS Backend, Vite Preview Frontend, and Cloudflare Tunnel in a self-healing
    watchdog loop independent of the IDE/editor so remote access stays up continuously
    while this Windows machine remains powered on and awake.

.DESCRIPTION
    Supports two modes:
      1. Quick Tunnel (default, free, no account): auto-restarts cloudflared if it exits
         and saves the latest https://*.trycloudflare.com URL to logs/CURRENT_PUBLIC_URL.txt.
         Note: Each restart generates a new random trycloudflare.com URL.
      2. Permanent Named Tunnel (-TunnelToken <TOKEN>): connects to a free Cloudflare Zero Trust
         Named Tunnel with a fixed, permanent 24/7 HTTPS URL (e.g. https://vpms.yourdomain.com).

    Usage:
      .\scripts\keep-remote-access-alive.ps1
      .\scripts\keep-remote-access-alive.ps1 -TunnelToken "<YOUR_CLOUDFLARE_TUNNEL_TOKEN>"
#>
[CmdletBinding()]
param(
    [string]$TunnelToken = "",
    [switch]$SkipBuild,
    [int]$CheckIntervalSeconds = 15
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot    = Split-Path -Parent $PSScriptRoot
$backendDir  = Join-Path $repoRoot "backend"
$frontendDir = Join-Path $repoRoot "frontend"
$toolsDir    = Join-Path $repoRoot "tools"
$logsDir     = Join-Path $repoRoot "logs"
$urlFile     = Join-Path $logsDir "CURRENT_PUBLIC_URL.txt"

New-Item -ItemType Directory -Force -Path $toolsDir | Out-Null
New-Item -ItemType Directory -Force -Path $logsDir | Out-Null

$fnmNode = Join-Path $env:APPDATA "fnm\node-versions\v24.24.0\installation"
if (Test-Path $fnmNode) { $env:PATH = "$fnmNode;$env:PATH" }
$nodeExe = (Get-Command node -ErrorAction Stop).Source
$uvExe   = Join-Path $backendDir ".venv\Scripts\uvicorn.exe"
$cfExe   = Join-Path $toolsDir "cloudflared.exe"

if (-not (Test-Path $cfExe)) {
    $cfGlobal = Get-Command cloudflared -ErrorAction SilentlyContinue
    if ($cfGlobal) { $cfExe = $cfGlobal.Source }
    else {
        Write-Host "Downloading official cloudflared binary..." -ForegroundColor Cyan
        & curl.exe -fSL --retry 3 -o $cfExe "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
        if ($LASTEXITCODE -ne 0) { throw "Failed to download cloudflared." }
    }
}

if (-not $SkipBuild) {
    Write-Host "Building frontend production bundle for fast remote loading..." -ForegroundColor Cyan
    Push-Location $frontendDir
    try {
        & npm run build
        if ($LASTEXITCODE -ne 0) { throw "Frontend build failed." }
    } finally {
        Pop-Location
    }
}

function Test-BackendUp {
    try {
        $h = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health" -TimeoutSec 3
        return ($h.status -eq "ok")
    } catch { return $false }
}

function Test-FrontendUp {
    try {
        $f = Invoke-WebRequest -Uri "http://localhost:5173/" -UseBasicParsing -TimeoutSec 3
        return ($f.StatusCode -eq 200)
    } catch { return $false }
}

$backendProc  = $null
$frontendProc = $null
$tunnelProc   = $null
$tunnelErr    = Join-Path $logsDir "watchdog-tunnel.err.log"
$tunnelOut    = Join-Path $logsDir "watchdog-tunnel.out.log"

Write-Host "Starting VPMS 24/7 Watchdog (Press Ctrl+C to stop cleanly)..." -ForegroundColor Green

try {
    while ($true) {
        if (-not (Test-BackendUp)) {
            if ($backendProc -and -not $backendProc.HasExited) {
                Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue
            }
            Write-Host "[$(Get-Date -Format 'HH:mm:ss')] Starting FastAPI backend on 127.0.0.1:8000..." -ForegroundColor Cyan
            $backendProc = Start-Process -FilePath $uvExe `
                -ArgumentList "app.main:app","--host","127.0.0.1","--port","8000" `
                -WorkingDirectory $backendDir `
                -RedirectStandardOutput (Join-Path $logsDir "watchdog-backend.out.log") `
                -RedirectStandardError (Join-Path $logsDir "watchdog-backend.err.log") `
                -WindowStyle Hidden -PassThru
            Start-Sleep -Seconds 3
        }

        if (-not (Test-FrontendUp)) {
            if ($frontendProc -and -not $frontendProc.HasExited) {
                Stop-Process -Id $frontendProc.Id -Force -ErrorAction SilentlyContinue
            }
            $viteBin = Join-Path $frontendDir "node_modules\vite\bin\vite.js"
            Write-Host "[$(Get-Date -Format 'HH:mm:ss')] Starting Vite preview frontend on localhost:5173..." -ForegroundColor Cyan
            $frontendProc = Start-Process -FilePath $nodeExe `
                -ArgumentList "`"$viteBin`"","preview","--host","localhost","--port","5173","--strictPort" `
                -WorkingDirectory $frontendDir `
                -RedirectStandardOutput (Join-Path $logsDir "watchdog-frontend.out.log") `
                -RedirectStandardError (Join-Path $logsDir "watchdog-frontend.err.log") `
                -WindowStyle Hidden -PassThru
            Start-Sleep -Seconds 3
        }

        if ($null -eq $tunnelProc -or $tunnelProc.HasExited) {
            Remove-Item $tunnelErr,$tunnelOut -ErrorAction SilentlyContinue
            if ($TunnelToken) {
                Write-Host "[$(Get-Date -Format 'HH:mm:ss')] Starting permanent Cloudflare Named Tunnel..." -ForegroundColor Cyan
                $tunnelProc = Start-Process -FilePath $cfExe `
                    -ArgumentList "tunnel","--no-autoupdate","--protocol","http2","run","--token",$TunnelToken `
                    -WorkingDirectory $repoRoot `
                    -RedirectStandardOutput $tunnelOut `
                    -RedirectStandardError $tunnelErr `
                    -WindowStyle Hidden -PassThru
                Set-Content -Path $urlFile -Value "Named Tunnel active (started $(Get-Date -Format 'u'))" -Encoding UTF8
            } else {
                Write-Host "[$(Get-Date -Format 'HH:mm:ss')] Starting Cloudflare Quick Tunnel (HTTP/2)..." -ForegroundColor Cyan
                $tunnelProc = Start-Process -FilePath $cfExe `
                    -ArgumentList "tunnel","--no-autoupdate","--protocol","http2","--url","http://localhost:5173" `
                    -WorkingDirectory $repoRoot `
                    -RedirectStandardOutput $tunnelOut `
                    -RedirectStandardError $tunnelErr `
                    -WindowStyle Hidden -PassThru

                $publicUrl = $null
                for ($i = 0; $i -lt 60; $i++) {
                    Start-Sleep -Milliseconds 500
                    $txt = ""
                    if (Test-Path $tunnelErr) { $txt += (Get-Content $tunnelErr -Raw -ErrorAction SilentlyContinue) }
                    if (Test-Path $tunnelOut) { $txt += (Get-Content $tunnelOut -Raw -ErrorAction SilentlyContinue) }
                    if ($txt -match "(https://[a-z0-9-]+\.trycloudflare\.com)") {
                        $publicUrl = $matches[1]
                        if ($txt -match "Registered tunnel connection") { break }
                    }
                    if ($tunnelProc.HasExited) { break }
                }

                if ($publicUrl) {
                    Set-Content -Path $urlFile -Value "$publicUrl`nUpdated: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" -Encoding UTF8
                    Write-Host "[$(Get-Date -Format 'HH:mm:ss')] LIVE Public HTTPS URL: $publicUrl (saved to logs\CURRENT_PUBLIC_URL.txt)" -ForegroundColor Yellow
                }
            }
        }

        Start-Sleep -Seconds $CheckIntervalSeconds
    }
}
finally {
    Write-Host "`nStopping VPMS watchdog processes..." -ForegroundColor Yellow
    foreach ($p in @($tunnelProc, $frontendProc, $backendProc)) {
        if ($p -and -not $p.HasExited) {
            Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
        }
    }
}
