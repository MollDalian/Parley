<#
.SYNOPSIS
    Stop the backend and frontend that were started with start.ps1.

.EXAMPLE
    .\stop.ps1

.EXAMPLE
    .\stop.ps1 -Logs
#>
[CmdletBinding()]
param(
    [switch]$Logs
)

$ErrorActionPreference = 'Stop'

$root = $PSScriptRoot
$runDir = Join-Path $root '.run'
$pidsFile = Join-Path $runDir 'pids.json'

# Without `-p tcp` netstat also lists IPv6: Vite listens on [::1] only.
function Get-ListeningPids([int]$port) {
    $found = @()
    foreach ($line in (netstat -ano)) {
        if ($line -match ('^\s*TCP\s+\S+:' + $port + '\s+\S+\s+LISTENING\s+(\d+)\s*$')) {
            $found += [int]$Matches[1]
        }
    }
    return @($found | Select-Object -Unique)
}

function Stop-Tree([int]$processId) {
    # First taskkill (also stops child processes), then Stop-Process if
    # taskkill is refused (for example in a restricted environment).
    $previousPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & taskkill /PID $processId /T /F *> $null
        if ($LASTEXITCODE -eq 0) {
            return $true
        }
    }
    catch {
    }
    finally {
        $ErrorActionPreference = $previousPreference
    }

    try {
        Stop-Process -Id $processId -Force -ErrorAction Stop
        return $true
    }
    catch {
        return $false
    }
}

function Stop-OnPort([int]$port) {
    $count = 0
    foreach ($listenerPid in (Get-ListeningPids $port)) {
        if (Stop-Tree $listenerPid) {
            $count++
        }
    }
    return $count
}

$components = @()

if (Test-Path $pidsFile) {
    $info = Get-Content $pidsFile -Raw | ConvertFrom-Json
    foreach ($name in @('frontend', 'backend')) {
        $component = $info.$name
        if ($null -ne $component) {
            $components += @{ name = $name; pid = $component.pid; port = $component.port }
        }
    }
}
else {
    # No record: fall back to the default ports.
    $components += @{ name = 'frontend'; pid = $null; port = 5173 }
    $components += @{ name = 'backend'; pid = $null; port = 8000 }
}

if ($components.Count -eq 0) {
    Write-Host 'There is nothing to stop.'
    exit 0
}

Write-Host 'Stopping the app...'
$total = 0

foreach ($component in $components) {
    $stopped = 0

    if ($null -ne $component.pid) {
        $process = Get-Process -Id $component.pid -ErrorAction SilentlyContinue
        if ($process) {
            if (Stop-Tree $component.pid) {
                $stopped++
            }
        }
    }

    # Leftovers of the same component (for example a restarted child process).
    $stopped += Stop-OnPort $component.port

    if ($stopped -gt 0) {
        Write-Host "  Stopped: $($component.name) (port $($component.port))"
        $total += $stopped
    }
    else {
        Write-Host "  Nothing to stop for $($component.name) (port $($component.port))"
    }
}

Remove-Item $pidsFile -ErrorAction SilentlyContinue

Write-Host ''
if ($total -gt 0) {
    Write-Host "Done. Stopped $total process(es)." -ForegroundColor Green
}
else {
    Write-Host 'Done. Nothing was running anymore.'
}

if ($Logs) {
    foreach ($name in @('backend', 'frontend')) {
        $logFile = Join-Path $runDir "$name.log"
        if (Test-Path $logFile) {
            Write-Host ""
            Write-Host "--- $name.log (last 20 lines) ---" -ForegroundColor Cyan
            Get-Content $logFile -Tail 20 -ErrorAction SilentlyContinue
        }
    }
}
