<#
.SYNOPSIS
    Creates a consistent daily backup of vpms_db using mysqldump --single-transaction.
    Reads DB credentials privately from .env without printing secrets.
#>
[CmdletBinding()]
param(
    [string]$MySqlDumpBin = "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe",
    [string]$OutputDir = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $repoRoot ".env"
if (-not (Test-Path $envPath)) {
    throw "Missing .env file at '$envPath'."
}

if (-not (Test-Path $MySqlDumpBin)) {
    $cmd = Get-Command mysqldump -ErrorAction SilentlyContinue
    if ($cmd) { $MySqlDumpBin = $cmd.Source }
    else { throw "mysqldump.exe not found at '$MySqlDumpBin'." }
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

$dbHost = if ($cfg.ContainsKey("DB_HOST")) { $cfg["DB_HOST"] } else { "127.0.0.1" }
$dbPort = if ($cfg.ContainsKey("DB_PORT")) { $cfg["DB_PORT"] } else { "3306" }
$dbUser = $cfg["DB_USER"]
$dbPass = $cfg["DB_PASSWORD"]
$dbName = $cfg["DB_NAME"]

if (-not $dbUser -or -not $dbPass -or -not $dbName) {
    throw "DB_USER, DB_PASSWORD, and DB_NAME must be configured in .env."
}

if (-not $OutputDir) {
    $OutputDir = Join-Path $repoRoot "backups"
}
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$outFile = Join-Path $OutputDir "${dbName}_${stamp}.sql"

$sw = [Diagnostics.Stopwatch]::StartNew()
$prevPwd = $env:MYSQL_PWD
try {
    $env:MYSQL_PWD = $dbPass
    & $MySqlDumpBin `
        --host=$dbHost `
        --port=$dbPort `
        --user=$dbUser `
        --single-transaction `
        --no-tablespaces `
        --triggers `
        --hex-blob `
        --default-character-set=utf8mb4 `
        --result-file=$outFile `
        $dbName
    if ($LASTEXITCODE -ne 0) {
        throw "mysqldump failed with exit code $LASTEXITCODE."
    }
}
finally {
    if ($null -eq $prevPwd) { Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue }
    else { $env:MYSQL_PWD = $prevPwd }
}
$sw.Stop()

$sizeKb = [Math]::Round((Get-Item $outFile).Length / 1KB, 2)
Write-Host "Backup succeeded: $outFile ($sizeKb KB) in $([Math]::Round($sw.Elapsed.TotalSeconds, 2))s." -ForegroundColor Green
