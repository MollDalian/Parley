<#
.SYNOPSIS
    Stopt de backend en frontend die met start.ps1 zijn gestart.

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
$pidsPad = Join-Path $runDir 'pids.json'

function Get-LuisterendePids([int]$poort) {
    $gevonden = @()
    foreach ($regel in (netstat -ano -p tcp)) {
        if ($regel -match ('^\s*TCP\s+\S+:' + $poort + '\s+\S+\s+LISTENING\s+(\d+)\s*$')) {
            $gevonden += [int]$Matches[1]
        }
    }
    return @($gevonden | Select-Object -Unique)
}

function Stop-Boom([int]$procesId) {
    # Eerst taskkill (stopt ook kindprocessen), daarna Stop-Process als
    # taskkill geweigerd wordt (bijvoorbeeld in een beperkte omgeving).
    $vorigeVoorkeur = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & taskkill /PID $procesId /T /F *> $null
        if ($LASTEXITCODE -eq 0) {
            return $true
        }
    }
    catch {
    }
    finally {
        $ErrorActionPreference = $vorigeVoorkeur
    }

    try {
        Stop-Process -Id $procesId -Force -ErrorAction Stop
        return $true
    }
    catch {
        return $false
    }
}

function Stop-OpPoort([int]$poort) {
    $aantal = 0
    foreach ($luisterPid in (Get-LuisterendePids $poort)) {
        if (Stop-Boom $luisterPid) {
            $aantal++
        }
    }
    return $aantal
}

$onderdelen = @()

if (Test-Path $pidsPad) {
    $info = Get-Content $pidsPad -Raw | ConvertFrom-Json
    foreach ($naam in @('frontend', 'backend')) {
        $onderdeel = $info.$naam
        if ($null -ne $onderdeel) {
            $onderdelen += @{ naam = $naam; pid = $onderdeel.pid; port = $onderdeel.port }
        }
    }
}
else {
    # Geen administratie: val terug op de standaardpoorten.
    $onderdelen += @{ naam = 'frontend'; pid = $null; port = 5173 }
    $onderdelen += @{ naam = 'backend'; pid = $null; port = 8000 }
}

if ($onderdelen.Count -eq 0) {
    Write-Host 'Er is niets om te stoppen.'
    exit 0
}

Write-Host 'App stoppen...'
$totaal = 0

foreach ($onderdeel in $onderdelen) {
    $gestopt = 0

    if ($null -ne $onderdeel.pid) {
        $proces = Get-Process -Id $onderdeel.pid -ErrorAction SilentlyContinue
        if ($proces) {
            if (Stop-Boom $onderdeel.pid) {
                $gestopt++
            }
        }
    }

    # Resten van hetzelfde onderdeel (bijvoorbeeld een herstart kindproces).
    $gestopt += Stop-OpPoort $onderdeel.port

    if ($gestopt -gt 0) {
        Write-Host "  Gestopt: $($onderdeel.naam) (poort $($onderdeel.port))"
        $totaal += $gestopt
    }
    else {
        Write-Host "  Niets te stoppen voor $($onderdeel.naam) (poort $($onderdeel.port))"
    }
}

Remove-Item $pidsPad -ErrorAction SilentlyContinue

Write-Host ''
if ($totaal -gt 0) {
    Write-Host "Klaar. $totaal proces(sen) gestopt." -ForegroundColor Green
}
else {
    Write-Host 'Klaar. Er draaide niets meer.'
}

if ($Logs) {
    foreach ($naam in @('backend', 'frontend')) {
        $pad = Join-Path $runDir "$naam.log"
        if (Test-Path $pad) {
            Write-Host ""
            Write-Host "--- $naam.log (laatste 20 regels) ---" -ForegroundColor Cyan
            Get-Content $pad -Tail 20 -ErrorAction SilentlyContinue
        }
    }
}
