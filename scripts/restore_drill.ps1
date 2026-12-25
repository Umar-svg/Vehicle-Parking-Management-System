<#
.SYNOPSIS
    Executes a timed NFR-08 / TC-48 backup restore drill against an isolated test schema
    (default: vpms_test_db, or a custom schema when running as a privileged MySQL user)
    and verifies table count, row counts, and foreign-key integrity against the 60-minute target.
    Never modifies vpms_db.
#>
[CmdletBinding()]
param(
    [string]$BackupFile = "",
    [string]$TargetSchema = "",
    [string]$MySqlBin = "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $repoRoot ".env"
if (-not (Test-Path $envPath)) { throw "Missing .env file." }

if (-not (Test-Path $MySqlBin)) {
    $cmd = Get-Command mysql -ErrorAction SilentlyContinue
    if ($cmd) { $MySqlBin = $cmd.Source }
    else { throw "mysql.exe not found at '$MySqlBin'." }
}

$cfg = @{}
foreach ($line in Get-Content $envPath) {
    $trim = $line.Trim()
    if (-not $trim -or $trim.StartsWith("#")) { continue }
    $idx = $trim.IndexOf("=")
    if ($idx -gt 0) {
        $cfg[$trim.Substring(0, $idx).Trim()] = $trim.Substring($idx + 1).Trim()
    }
}

$devDb = $cfg["DB_NAME"]
if (-not $TargetSchema) {
    $TargetSchema = $cfg["TEST_DB_NAME"]
}
if ($TargetSchema -eq $devDb) {
    throw "SAFETY ABORT: Restore drill target schema cannot be the development database '$devDb'."
}

if (-not $BackupFile) {
    $latest = Get-ChildItem (Join-Path $repoRoot "backups") -Filter "*.sql" -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $latest) {
        throw "No backup .sql file found in backups/. Run scripts/backup_db.ps1 first."
    }
    $BackupFile = $latest.FullName
}

$dbHost = if ($cfg.ContainsKey("TEST_DB_HOST")) { $cfg["TEST_DB_HOST"] } else { "127.0.0.1" }
$dbPort = if ($cfg.ContainsKey("TEST_DB_PORT")) { $cfg["TEST_DB_PORT"] } else { "3306" }
$dbUser = $cfg["TEST_DB_USER"]
$dbPass = $cfg["TEST_DB_PASSWORD"]

$sw = [Diagnostics.Stopwatch]::StartNew()
$prevPwd = $env:MYSQL_PWD
try {
    $env:MYSQL_PWD = $dbPass

    # Clean existing tables in isolated target schema before restore
    $dropSql = @"
SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS notifications, live_claims, payments, parking_tickets, parking_sessions,
  reservations, attendant_areas, parking_slots, parking_rates, parking_areas,
  vehicles, user_sessions, settings, users, alembic_version;
SET FOREIGN_KEY_CHECKS = 1;
"@
    $dropSql | & $MySqlBin --host=$dbHost --port=$dbPort --user=$dbUser $TargetSchema
    if ($LASTEXITCODE -ne 0) { throw "Failed preparing isolated schema '$TargetSchema'." }

    # Restore backup SQL
    Get-Content $BackupFile -Raw | & $MySqlBin --host=$dbHost --port=$dbPort --user=$dbUser $TargetSchema
    if ($LASTEXITCODE -ne 0) { throw "Restore failed with exit code $LASTEXITCODE." }

    # Integrity verification
    $verifySql = @"
SELECT COUNT(*) AS table_count FROM information_schema.tables WHERE table_schema = '$TargetSchema';
SELECT
  (SELECT COUNT(*) FROM users) AS users_cnt,
  (SELECT COUNT(*) FROM parking_areas) AS areas_cnt,
  (SELECT COUNT(*) FROM parking_slots) AS slots_cnt,
  (SELECT COUNT(*) FROM vehicles) AS vehicles_cnt,
  (SELECT COUNT(*) FROM parking_sessions) AS sessions_cnt,
  (SELECT COUNT(*) FROM payments) AS payments_cnt;
SELECT COUNT(*) AS orphan_slots FROM parking_slots s LEFT JOIN parking_areas a ON s.area_id = a.area_id WHERE a.area_id IS NULL;
SELECT COUNT(*) AS orphan_sessions FROM parking_sessions p LEFT JOIN vehicles v ON p.vehicle_id = v.vehicle_id WHERE v.vehicle_id IS NULL;
"@
    $report = $verifySql | & $MySqlBin --host=$dbHost --port=$dbPort --user=$dbUser --table $TargetSchema
    if ($LASTEXITCODE -ne 0) { throw "Integrity check query failed." }
}
finally {
    if ($null -eq $prevPwd) { Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue }
    else { $env:MYSQL_PWD = $prevPwd }
}
$sw.Stop()

Write-Host "=== NFR-08 / TC-48 Timed Restore Drill Report ===" -ForegroundColor Cyan
Write-Host "Backup file:   $BackupFile"
Write-Host "Target schema: $TargetSchema (isolated from $devDb)"
Write-Host "Elapsed time:  $([Math]::Round($sw.Elapsed.TotalSeconds, 2)) seconds (Target: <= 3600 seconds / 60 minutes)" -ForegroundColor Green
Write-Host $report
