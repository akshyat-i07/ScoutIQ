[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'scripts/startup-port.ps1')

$database = 'scoutiq_real'
$backendPort = 8001
$frontendPort = 5173
$backendUrl = "http://127.0.0.1:$backendPort"
$frontendUrl = "http://127.0.0.1:$frontendPort"
$python = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
$vite = Join-Path $PSScriptRoot 'frontend/node_modules/vite/bin/vite.js'

function Start-ScoutIQService {
    param([string]$Service, [string[]]$Arguments, [string]$HealthUrl)
    $logRoot = Join-Path $PSScriptRoot '.phase2/startup'
    New-Item -ItemType Directory -Path $logRoot -Force | Out-Null
    $stamp = [Guid]::NewGuid().ToString('N').Substring(0, 8)
    $outLog = Join-Path $logRoot "$Service-$stamp.log"
    $errLog = Join-Path $logRoot "$Service-$stamp-error.log"
    $child = Start-Process powershell.exe -PassThru -WindowStyle Hidden -WorkingDirectory $PSScriptRoot `
        -ArgumentList (@('-NoProfile', '-ExecutionPolicy', 'RemoteSigned', '-File', ".\start-$Service.ps1") + $Arguments) `
        -RedirectStandardOutput $outLog -RedirectStandardError $errLog
    Write-Host "Starting ScoutIQ $Service. Logs are in $logRoot."

    $deadline = [DateTime]::UtcNow.AddSeconds(30)
    while ([DateTime]::UtcNow -lt $deadline) {
        try {
            Assert-ScoutIQTarget -Url $HealthUrl -Database $database -BackendPort $backendPort
            return
        } catch {
            $child.Refresh()
            if ($child.HasExited) { break }
            Start-Sleep -Milliseconds 350
        }
    }
    throw "ScoutIQ $Service did not become ready at $HealthUrl. Check $outLog and $errLog. Expected database '$database' on backend port $backendPort."
}

# Check both port owners before launching anything. Never stop a listener here.
$backendRunning = Test-ScoutIQListener -Port $backendPort -Service backend -LauncherPath $python
$frontendRunning = Test-ScoutIQListener -Port $frontendPort -Service frontend -LauncherPath $vite
if ($backendRunning) {
    Assert-ScoutIQTarget -Url "$backendUrl/health" -Database $database -BackendPort $backendPort
} else {
    Start-ScoutIQService -Service backend -Arguments @('-Database', $database, '-Port', $backendPort) -HealthUrl "$backendUrl/health"
}

if ($frontendRunning) {
    Assert-ScoutIQTarget -Url "$frontendUrl/api/health" -Database $database -BackendPort $backendPort
} else {
    Start-ScoutIQService -Service frontend -Arguments @('-Port', $frontendPort, '-BackendPort', $backendPort) -HealthUrl "$frontendUrl/api/health"
}
Write-Host "ScoutIQ is ready at $frontendUrl. Backend: $backendUrl. PostgreSQL database: $database."
