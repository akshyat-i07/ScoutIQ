[CmdletBinding()]
param(
    [ValidateRange(1, 65535)]
    [int]$Port = 5173,
    [ValidateRange(1, 65535)]
    [int]$BackendPort = 8001
)
$ErrorActionPreference = 'Stop'
$frontend = Join-Path $PSScriptRoot 'frontend'
. (Join-Path $PSScriptRoot 'scripts/startup-port.ps1')
$vitePath = Join-Path $frontend 'node_modules/vite/bin/vite.js'
$previousBackend = $env:VITE_BACKEND_URL
$previousApi = $env:VITE_API_URL
if (Test-ScoutIQListener -Port $Port -Service frontend -LauncherPath $vitePath) {
    $database = if ($BackendPort -eq 8001) { 'scoutiq_real' } else { '' }
    Assert-ScoutIQTarget -Url "http://127.0.0.1:$Port/api/health" -Database $database -BackendPort $BackendPort
    return
}
if (!(Test-Path -LiteralPath (Join-Path $frontend 'node_modules/vite'))) {
    throw 'Frontend packages are missing. Run npm.cmd --prefix frontend ci from the project root.'
}
try {
    $env:VITE_BACKEND_URL = "http://127.0.0.1:$BackendPort"
    $env:VITE_API_URL = '/api/v1'
    & npm.cmd --prefix $frontend run dev -- --port $Port
    if ($LASTEXITCODE -ne 0) { throw "The ScoutIQ frontend exited with code $LASTEXITCODE." }
} finally {
    $env:VITE_BACKEND_URL = $previousBackend
    $env:VITE_API_URL = $previousApi
}
