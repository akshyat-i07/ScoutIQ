function Assert-ScoutIQTarget {
    param(
        [Parameter(Mandatory)][string]$Url,
        [string]$Database,
        [Parameter(Mandatory)][int]$BackendPort
    )
    $expected = if ($Database) { "database '$Database' on backend port $BackendPort" } else { "backend port $BackendPort" }
    try {
        $probe = Invoke-WebRequest -Uri $Url -UseBasicParsing -MaximumRedirection 0 -TimeoutSec 3 -ErrorAction Stop
        $activeDatabase = [string]($probe.Headers['X-ScoutIQ-Database'] | Select-Object -First 1)
        $activePort = [string]($probe.Headers['X-ScoutIQ-Backend-Port'] | Select-Object -First 1)
        if ($probe.StatusCode -eq 200 -and $activePort -eq [string]$BackendPort -and
            (!$Database -or $activeDatabase -eq $Database)) { return }
    } catch {
        # Report the expected target without printing proxy or database errors.
    }
    throw "ScoutIQ could not verify $expected through $Url. Check PostgreSQL and the service logs. If the service is using old settings, press Ctrl+C in its terminal and start it again."
}

function Test-ScoutIQListener {
    param(
        [Parameter(Mandatory)][int]$Port,
        [Parameter(Mandatory)][ValidateSet('backend', 'frontend')][string]$Service,
        [Parameter(Mandatory)][string]$LauncherPath
    )

    $url = "http://127.0.0.1:$Port"
    $listeners = @(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object {
        $_.LocalPort -eq $Port -and $_.LocalAddress -in @('127.0.0.1', '0.0.0.0', '::', '::ffff:127.0.0.1')
    })
    if (!$listeners.Count) { return $false }

    $expectedPath = [IO.Path]::GetFullPath($LauncherPath)
    foreach ($ownerId in ($listeners.OwningProcess | Sort-Object -Unique)) {
        $process = Get-CimInstance Win32_Process -Filter "ProcessId=$ownerId" -ErrorAction SilentlyContinue
        # Uvicorn reload workers are spawned Python children of the verified foreground launcher.
        if ($Service -eq 'backend' -and $process.Name -eq 'python.exe' -and
            $process.CommandLine -match '\bmultiprocessing\.spawn\b.*\bspawn_main\b' -and $process.ParentProcessId) {
            $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($process.ParentProcessId)" -ErrorAction SilentlyContinue
        }
        $arguments = @([regex]::Matches([string]$process.CommandLine, '"[^"]*"|[^\s"]+') | ForEach-Object {
            $_.Value.Trim('"')
        })
        $matchesLauncher = $false
        foreach ($argument in @($process.ExecutablePath) + $arguments) {
            if ($argument -and $argument -match '^(?:[A-Za-z]:[\\/]|\\\\)' -and
                [IO.Path]::GetFileName($argument) -eq [IO.Path]::GetFileName($expectedPath)) {
                try {
                    if ([IO.Path]::GetFullPath($argument) -eq $expectedPath) { $matchesLauncher = $true; break }
                } catch [System.ArgumentException] {
                    # An argument that is not a valid Windows path cannot identify a launcher.
                }
            }
        }
        $matchesService = if ($Service -eq 'backend') {
            $process.Name -eq 'python.exe' -and ($arguments -join ' ') -match '(?:^|\s)-m uvicorn scoutiq_api\.main:app(?:\s|$)'
        } else {
            $process.Name -eq 'node.exe'
        }
        $isScoutIQ = $matchesLauncher -and $matchesService
        if (!$isScoutIQ) {
            $processName = if ($process.Name) { " ($($process.Name))" } else { '' }
            throw "Port $Port is occupied by PID $ownerId$processName, which could not be identified as this ScoutIQ $Service. Close that application yourself if appropriate, or run .\start-$Service.ps1 -Port <free-port>."
        }
    }

    $healthy = $false
    try {
        $healthUrl = if ($Service -eq 'backend') { "$url/health" } else { "$url/" }
        $response = Invoke-WebRequest -Uri $healthUrl -UseBasicParsing -MaximumRedirection 0 -TimeoutSec 3 -ErrorAction Stop
        if ($response.StatusCode -eq 200) {
            $healthy = if ($Service -eq 'backend') {
                ($response.Content | ConvertFrom-Json -ErrorAction Stop).status -eq 'ok'
            } else {
                $response.Content -match '<title>ScoutIQ\b' -and $response.Content -match 'src="/src/main\.tsx(?:\?[^"]*)?"'
            }
        }
    } catch {
        # The process identity was verified above. Treat a failed HTTP probe as unhealthy.
    }
    if (!$healthy) {
        $ownerList = ($listeners.OwningProcess | Sort-Object -Unique) -join ', '
        $databaseHint = if ($Service -eq 'backend') { ' Check that local PostgreSQL is running and reachable.' } else { '' }
        throw "The ScoutIQ $Service at $url is unhealthy (PID $ownerList). If it is starting or reloading, wait and retry. Otherwise press Ctrl+C in its original terminal.$databaseHint Then run .\start-$Service.ps1 -Port $Port again."
    }
    Write-Host "ScoutIQ $Service is already running at $url."
    return $true
}
