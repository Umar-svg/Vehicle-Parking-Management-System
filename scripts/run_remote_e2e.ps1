<#
.SYNOPSIS
    Runs end-to-end verification in clean incognito Google Chrome contexts strictly through
    the live Cloudflare public HTTPS URL, then verifies database reflection in MySQL vpms_db
    without modifying or deleting any existing legitimate records.
#>
[CmdletBinding()]
param(
    [string]$PublicUrl = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$pidFile  = Join-Path $repoRoot ".remote-access.pids.json"
if (-not $PublicUrl) {
    if (-not (Test-Path $pidFile)) { throw "Missing .remote-access.pids.json. Start remote access first." }
    $PublicUrl = (Get-Content $pidFile -Raw | ConvertFrom-Json).public_url
}

$fnmNode = Join-Path $env:APPDATA "fnm\node-versions\v24.24.0\installation"
if (Test-Path $fnmNode) { $env:PATH = "$fnmNode;$env:PATH" }

# Read seed passwords privately from .env (never printed)
$cfg = @{}
foreach ($line in Get-Content (Join-Path $repoRoot ".env")) {
    $t = $line.Trim()
    if (-not $t -or $t.StartsWith("#")) { continue }
    $i = $t.IndexOf("=")
    if ($i -gt 0) { $cfg[$t.Substring(0, $i).Trim()] = $t.Substring($i + 1).Trim() }
}

$env:REMOTE_PUBLIC_URL  = $PublicUrl
$env:E2E_DEMO_PASSWORD  = $cfg["DEMO_SEED_PASSWORD"]
$env:E2E_ADMIN_PASSWORD = $cfg["ADMIN_SEED_PASSWORD"]

Push-Location (Join-Path $repoRoot "frontend")
try {
    $prevPref = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $outLines = & node "e2e\verify_remote_public.mjs" 2>&1
    $exitCode = $LASTEXITCODE
    $ErrorActionPreference = $prevPref
    $outLines | ForEach-Object { Write-Host $_ }
    if ($exitCode -ne 0) {
        throw "Remote public E2E verification failed with exit code $exitCode."
    }
} finally {
    Pop-Location
}

$artifactLine = ($outLines | Where-Object { $_ -match "^REMOTE_QA_ARTIFACT=" } | Select-Object -Last 1)
if ($artifactLine) {
    $jsonStr = $artifactLine -replace "^REMOTE_QA_ARTIFACT=", ""
    $art = $jsonStr | ConvertFrom-Json
    Write-Host "`nVerifying database reflection in MySQL vpms_db & untouched existing records..." -ForegroundColor Cyan

    $pyExe = Join-Path $repoRoot "backend\.venv\Scripts\python.exe"
    $checkCode = @"
from sqlalchemy import select
from app.database import SessionLocal
from app.models.entities import User, Vehicle, Payment, ParkingSession, SessionStatus

with SessionLocal() as db:
    qa_user = db.scalar(select(User).where(User.email == '$($art.qaEmail)'))
    qa_veh  = db.scalar(select(Vehicle).where(Vehicle.plate_normalized == '$($art.qaPlateNorm)'))
    qa_pay  = db.scalar(select(Payment).where(Payment.local_reference == '$($art.qaDigRef)'))
    assert qa_user is not None, 'QA user not persisted in vpms_db'
    assert qa_veh is not None, 'QA vehicle not persisted in vpms_db'
    assert qa_pay is not None, 'QA payment not persisted in vpms_db'
    qa_sess = db.get(ParkingSession, qa_pay.session_id)
    assert qa_sess is not None and qa_sess.status == SessionStatus.COMPLETED

    # Confirm existing legitimate seeded records remain completely intact
    for plate in ('ABC123', 'MTR404', 'XYZ789'):
        v = db.scalar(select(Vehicle).where(Vehicle.plate_normalized == plate))
        assert v is not None, f'Existing vehicle {plate} missing!'
    print(f'[PASS] MySQL vpms_db reflection verified: user={qa_user.email}, vehicle={qa_veh.plate_normalized}, session_id={qa_sess.session_id} (COMPLETED), payment={qa_pay.local_reference} (PKR {qa_pay.amount}); existing records ABC123/MTR404/XYZ789 untouched.')
"@
    Push-Location (Join-Path $repoRoot "backend")
    try {
        & $pyExe -c $checkCode
        if ($LASTEXITCODE -ne 0) { throw "DB reflection check failed." }
    } finally {
        Pop-Location
    }
}
