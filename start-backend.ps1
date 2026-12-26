[CmdletBinding()]
param(
    [switch]$Configure,
    [string]$DatabaseUser = 'scoutiq',
    [ValidatePattern('^[A-Za-z_][A-Za-z0-9_]*$')]
    [string]$Database = 'scoutiq_real',
    [ValidateRange(1, 65535)]
    [int]$Port = 8001
)

$ErrorActionPreference = 'Stop'
$configPath = Join-Path $PSScriptRoot '.env.postgres.clixml'
$pythonPath = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'

if ($Configure) {
    $credential = Get-Credential -UserName $DatabaseUser -Message 'Enter the PostgreSQL login for ScoutIQ. Windows encrypts the saved password for this user.'
    if (!$credential -or !$credential.UserName -or $credential.Password.Length -eq 0) {
        throw 'No PostgreSQL credential was saved.'
    }
    $credential | Export-Clixml -LiteralPath $configPath
    Write-Host 'Saved the PostgreSQL credential in the ignored, Windows-encrypted local configuration.'
    return
}

. (Join-Path $PSScriptRoot 'scripts/startup-port.ps1')
if (Test-ScoutIQListener -Port $Port -Service backend -LauncherPath $pythonPath) {
    Assert-ScoutIQTarget -Url "http://127.0.0.1:$Port/health" -Database $Database -BackendPort $Port
    Write-Host "ScoutIQ backend ready on port $Port using PostgreSQL database '$Database'."
    return
}

if (!(Test-Path -LiteralPath $configPath -PathType Leaf)) {
    throw 'First run .\start-backend.ps1 -Configure and enter your PostgreSQL credentials in the local prompt.'
}
if (!(Test-Path -LiteralPath $pythonPath -PathType Leaf)) {
    throw 'The ScoutIQ virtual environment is missing. See docs/BACKEND.md.'
}
& $pythonPath -c 'import dotenv, uvicorn, fastapi, psycopg, sqlalchemy, google.genai' 2>$null
if ($LASTEXITCODE -ne 0) {
    throw 'Backend packages are missing. Run .venv/Scripts/python.exe -m pip install -r requirements.txt from the project root.'
}

$previousUrl = $env:SCOUTIQ_DATABASE_URL
Push-Location -LiteralPath $PSScriptRoot
try {
    $credential = Import-Clixml -LiteralPath $configPath
    if ($credential -isnot [System.Management.Automation.PSCredential]) {
        throw 'The PostgreSQL credential file is invalid. Run .\start-backend.ps1 -Configure.'
    }
    $escapedUser = [Uri]::EscapeDataString($credential.UserName)
    $escapedPassword = [Uri]::EscapeDataString($credential.GetNetworkCredential().Password)
    $env:SCOUTIQ_DATABASE_URL = "postgresql+psycopg://${escapedUser}:${escapedPassword}@127.0.0.1:5432/$Database"
    Remove-Variable escapedPassword, credential
    Write-Host "Starting ScoutIQ with PostgreSQL database '$Database' on backend port $Port."
    # Limit Uvicorn to importable source packages. Data, dependency and artifact trees are outside these roots.
    & $pythonPath -m uvicorn scoutiq_api.main:app --host 127.0.0.1 --port $Port --no-access-log `
        --reload --reload-dir scoutiq_api --reload-dir scoutiq_db --reload-dir scoutiq_ingest
    if ($LASTEXITCODE -ne 0) {
        throw "The ScoutIQ backend exited with code $LASTEXITCODE."
    }
} finally {
    $env:SCOUTIQ_DATABASE_URL = $previousUrl
    Pop-Location
}

