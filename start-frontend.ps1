[CmdletBinding()]
param(
    [ValidateRange(1, 65535)]
    [int]$Port = 5173,
    [ValidateRange(1, 65535)]
    [int]$BackendPort = 8001,
    [switch]$WaitForBackend
)
$ErrorActionPreference = 'Stop'
$frontend = Join-Path $PSScriptRoot 'frontend'
. (Join-Path $PSScriptRoot 'scripts/startup-port.ps1')
$vitePath = Join-Path $frontend 'node_modules/vite/bin/vite.js'
$previousBackend = $env:VITE_BACKEND_URL
$previousApi = $env:VITE_API_URL
if (Test-ScoutIQListener -Port $Port -Service frontend -LauncherPath $vitePath) {
    Assert-ScoutIQTarget -Url "http://127.0.0.1:$Port/api/health" -BackendPort $BackendPort
    Write-Host "ScoutIQ frontend ready on port $Port."
    return
}
if (!(Test-Path -LiteralPath (Join-Path $frontend 'package.json') -PathType Leaf)) {
    throw 'Missing frontend/package.json. Restore the ScoutIQ frontend directory.'
}
if (!(Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
    throw 'npm.cmd is unavailable. Install Node.js and reopen PowerShell.'
}
if (!(Test-Path -LiteralPath $vitePath -PathType Leaf)) {
    throw 'Frontend packages are missing. Run npm.cmd --prefix frontend ci from the project root.'
}
if ($WaitForBackend) {
    $deadline = [DateTime]::UtcNow.AddSeconds(30)
    $backendReady = $false
    while ([DateTime]::UtcNow -lt $deadline -and !$backendReady) {
        try {
            Assert-ScoutIQTarget -Url "http://127.0.0.1:$BackendPort/health" -BackendPort $BackendPort
            $backendReady = $true
        } catch {
            Start-Sleep -Milliseconds 300
        }
    }
    if (!$backendReady) {
        throw "ScoutIQ backend did not become ready on port $BackendPort. Check the backend terminal and PostgreSQL."
    }
}
try {
    $env:VITE_BACKEND_URL = "http://127.0.0.1:$BackendPort"
    $env:VITE_API_URL = '/api/v1'
    Write-Host "ScoutIQ frontend proxy targets $env:VITE_BACKEND_URL."
    & npm.cmd --prefix $frontend run dev -- --port $Port --strictPort
    if ($LASTEXITCODE -ne 0) { throw "The ScoutIQ frontend exited with code $LASTEXITCODE." }
} finally {
    $env:VITE_BACKEND_URL = $previousBackend
    $env:VITE_API_URL = $previousApi
}
