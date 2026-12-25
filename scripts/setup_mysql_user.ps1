<#
.SYNOPSIS
    Privately provisions the dedicated MySQL user (vpms_app) for vpms_db and vpms_test_db
    and populates your local .env file without echoing secrets to the terminal.
#>
[CmdletBinding()]
param(
    [string]$MySqlBin = "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe",
    [string]$RootUser = "root",
    [string]$DbHost = "127.0.0.1",
    [int]$DbPort = 3306,
    [string]$AppUser = "vpms_app"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not (Test-Path $MySqlBin)) {
    $cmd = Get-Command mysql -ErrorAction SilentlyContinue
    if ($cmd) { $MySqlBin = $cmd.Source }
    else { throw "mysql.exe not found at '$MySqlBin'. Pass -MySqlBin with the correct path." }
}

function ConvertFrom-SecureToPlain([Security.SecureString]$sec) {
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}

Write-Host "VPMS Dedicated MySQL User Setup (vpms_db & vpms_test_db)" -ForegroundColor Cyan
$rootSec = Read-Host "Enter MySQL '$RootUser' password (hidden)" -AsSecureString
$appSec  = Read-Host "Choose password for '$AppUser' (hidden)" -AsSecureString
$adminSec = Read-Host "Choose password for seeded Admin account (hidden, min 8 chars)" -AsSecureString
$demoSec  = Read-Host "Choose password for seeded Demo driver/attendant accounts (hidden, min 8 chars)" -AsSecureString

$rootPlain  = ConvertFrom-SecureToPlain $rootSec
$appPlain   = ConvertFrom-SecureToPlain $appSec
$adminPlain = ConvertFrom-SecureToPlain $adminSec
$demoPlain  = ConvertFrom-SecureToPlain $demoSec

if ([string]::IsNullOrWhiteSpace($appPlain) -or $adminPlain.Length -lt 8 -or $demoPlain.Length -lt 8) {
    throw "Passwords cannot be empty, and admin/demo passwords must be at least 8 characters."
}

$escapedAppPass = $appPlain.Replace("\", "\\").Replace("'", "''")
$sql = @"
CREATE DATABASE IF NOT EXISTS ``vpms_db`` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE IF NOT EXISTS ``vpms_test_db`` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS '$AppUser'@'localhost' IDENTIFIED BY '$escapedAppPass';
CREATE USER IF NOT EXISTS '$AppUser'@'127.0.0.1' IDENTIFIED BY '$escapedAppPass';
ALTER USER '$AppUser'@'localhost' IDENTIFIED BY '$escapedAppPass';
ALTER USER '$AppUser'@'127.0.0.1' IDENTIFIED BY '$escapedAppPass';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, INDEX, REFERENCES, CREATE TEMPORARY TABLES, LOCK TABLES, SHOW VIEW, TRIGGER ON ``vpms_db``.* TO '$AppUser'@'localhost';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, INDEX, REFERENCES, CREATE TEMPORARY TABLES, LOCK TABLES, SHOW VIEW, TRIGGER ON ``vpms_db``.* TO '$AppUser'@'127.0.0.1';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, INDEX, REFERENCES, CREATE TEMPORARY TABLES, LOCK TABLES, SHOW VIEW, TRIGGER ON ``vpms_test_db``.* TO '$AppUser'@'localhost';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, INDEX, REFERENCES, CREATE TEMPORARY TABLES, LOCK TABLES, SHOW VIEW, TRIGGER ON ``vpms_test_db``.* TO '$AppUser'@'127.0.0.1';
FLUSH PRIVILEGES;
"@

$prevPwd = $env:MYSQL_PWD
try {
    $env:MYSQL_PWD = $rootPlain
    $sql | & $MySqlBin -h $DbHost -P $DbPort -u $RootUser
    if ($LASTEXITCODE -ne 0) {
        throw "MySQL user setup failed with exit code $LASTEXITCODE."
    }
    Write-Host "MySQL user '$AppUser' provisioned for vpms_db and vpms_test_db." -ForegroundColor Green

    $env:MYSQL_PWD = $appPlain
    "SELECT 'VPMS_DB_OK' AS status;" | & $MySqlBin -h $DbHost -P $DbPort -u $AppUser vpms_db | Out-Null
    "SELECT 'VPMS_TEST_DB_OK' AS status;" | & $MySqlBin -h $DbHost -P $DbPort -u $AppUser vpms_test_db | Out-Null
    Write-Host "Verified '$AppUser' connectivity to both vpms_db and vpms_test_db." -ForegroundColor Green
}
finally {
    if ($null -eq $prevPwd) { Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue }
    else { $env:MYSQL_PWD = $prevPwd }
}

$repoRoot = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $repoRoot ".env"
$templatePath = Join-Path $repoRoot ".env.example"
$content = Get-Content $templatePath -Raw
$content = $content -replace "(?m)^DB_HOST=.*$", "DB_HOST=$DbHost"
$content = $content -replace "(?m)^DB_PORT=.*$", "DB_PORT=$DbPort"
$content = $content -replace "(?m)^DB_USER=.*$", "DB_USER=$AppUser"
$content = $content -replace "(?m)^DB_PASSWORD=.*$", "DB_PASSWORD=$appPlain"
$content = $content -replace "(?m)^TEST_DB_HOST=.*$", "TEST_DB_HOST=$DbHost"
$content = $content -replace "(?m)^TEST_DB_PORT=.*$", "TEST_DB_PORT=$DbPort"
$content = $content -replace "(?m)^TEST_DB_USER=.*$", "TEST_DB_USER=$AppUser"
$content = $content -replace "(?m)^TEST_DB_PASSWORD=.*$", "TEST_DB_PASSWORD=$appPlain"
$content = $content -replace "(?m)^ADMIN_SEED_PASSWORD=.*$", "ADMIN_SEED_PASSWORD=$adminPlain"
$content = $content -replace "(?m)^DEMO_SEED_PASSWORD=.*$", "DEMO_SEED_PASSWORD=$demoPlain"
Set-Content -Path $envPath -Value $content -Encoding UTF8 -NoNewline

Write-Host "Wrote local credentials to .env (ignored by Git)." -ForegroundColor Green
