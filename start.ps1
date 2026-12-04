<#
.SYNOPSIS
    Start de Chat AI-app lokaal: Python-backend + Vite-frontend.

.DESCRIPTION
    Controleert Python en Node, maakt zo nodig de virtuele omgeving en
    node_modules aan, waarschuwt als Ollama niet draait en start daarna
    de servers op de achtergrond. Logs komen in de map .run.

.EXAMPLE
    .\start.ps1

.EXAMPLE
    .\start.ps1 -BackendOnly

.EXAMPLE
    .\start.ps1 -NoReload

.EXAMPLE
    .\start.ps1 -FrontendPort 5174 -NoBrowser
#>
[CmdletBinding()]
param(
    [switch]$BackendOnly,
    [switch]$NoBrowser,
    [switch]$NoReload,
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 5173
)

$ErrorActionPreference = 'Stop'

$root = $PSScriptRoot
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'
$runDir = Join-Path $root '.run'

if (-not (Test-Path $runDir)) {
    New-Item -ItemType Directory -Path $runDir | Out-Null
}

function Write-Stap([string]$tekst) {
    Write-Host ""
    Write-Host "==> $tekst" -ForegroundColor Cyan
}

function Write-Ok([string]$tekst) {
    Write-Host "    $tekst" -ForegroundColor Green
}

function Write-LetOp([string]$tekst) {
    Write-Host "    $tekst" -ForegroundColor Yellow
}

# Leest de luisterende processen op een poort via netstat (betrouwbaarder
# dan Get-NetTCPConnection, dat niet overal beschikbaar is).
function Get-LuisterendePids([int]$poort) {
    $gevonden = @()
    foreach ($regel in (netstat -ano -p tcp)) {
        if ($regel -match ('^\s*TCP\s+\S+:' + $poort + '\s+\S+\s+LISTENING\s+(\d+)\s*$')) {
            $gevonden += [int]$Matches[1]
        }
    }
    return @($gevonden | Select-Object -Unique)
}

function Test-PoortBezet([int]$poort) {
    return (Get-LuisterendePids $poort).Count -gt 0
}

function Test-TcpPoort([string]$doel, [int]$poort) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $resultaat = $client.BeginConnect($doel, $poort, $null, $null)
        if ($resultaat.AsyncWaitHandle.WaitOne(300)) {
            $client.EndConnect($resultaat)
            return $true
        }
        return $false
    }
    catch {
        return $false
    }
    finally {
        $client.Close()
    }
}

function Show-LogStaart([string]$pad) {
    if (-not (Test-Path $pad)) {
        return
    }
    $regels = Get-Content $pad -Tail 12 -ErrorAction SilentlyContinue
    if ($regels) {
        Write-Host '    Laatste regels uit het logboek:' -ForegroundColor DarkGray
        foreach ($regel in $regels) {
            Write-Host "      $regel" -ForegroundColor DarkGray
        }
    }
}

function Test-OllamaDraait {
    try {
        $antwoord = Invoke-WebRequest -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 3 -UseBasicParsing
        return $antwoord.StatusCode -eq 200
    }
    catch {
        return $false
    }
}

# ---------------------------------------------------------------- Python

Write-Stap 'Python controleren'
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    throw 'Python is niet gevonden. Installeer Python 3.10 of nieuwer via https://python.org.'
}
Write-Ok (& $python.Source --version)

$venvPython = Join-Path $backend '.venv\Scripts\python.exe'
if (-not (Test-Path $venvPython)) {
    Write-Stap 'Virtuele omgeving aanmaken (backend/.venv)'
    & $python.Source -m venv (Join-Path $backend '.venv')
    if ($LASTEXITCODE -ne 0) {
        throw 'Kon de virtuele omgeving niet aanmaken. Probeer: python -m venv backend\.venv'
    }
    Write-Ok 'Aangemaakt'
}

& $venvPython -c "import fastapi, uvicorn, httpx, dotenv" *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Stap 'Python-pakketten installeren (eenmalig, kan even duren)'
    & $venvPython -m pip install --quiet --upgrade pip
    & $venvPython -m pip install --quiet -r (Join-Path $backend 'requirements.txt')
    if ($LASTEXITCODE -ne 0) {
        throw 'Installeren van de Python-pakketten is mislukt.'
    }
    Write-Ok 'Klaar'
}

# ---------------------------------------------------------------- Node

$useFrontend = -not $BackendOnly
$npm = $null
if ($useFrontend) {
    Write-Stap 'Node en frontend controleren'
    $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if (-not $npm) {
        throw 'npm is niet gevonden. Installeer Node.js 22 of nieuwer via https://nodejs.org.'
    }
    Write-Ok (& $npm.Source --version)

    if (-not (Test-Path (Join-Path $frontend 'node_modules'))) {
        Write-Stap 'Frontend-pakketten installeren (eenmalig, kan even duren)'
        Push-Location $frontend
        try {
            & $npm.Source install --no-audit --no-fund
            if ($LASTEXITCODE -ne 0) {
                throw 'Installeren van de frontend-pakketten is mislukt.'
            }
        }
        finally {
            Pop-Location
        }
        Write-Ok 'Klaar'
    }
}

# ---------------------------------------------------------------- Ollama

Write-Stap 'Ollama controleren'
if (Test-OllamaDraait) {
    Write-Ok 'Ollama is bereikbaar op http://127.0.0.1:11434'
    try {
        $tags = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 3
        $modellen = @($tags.models | ForEach-Object { $_.name })
        if ($modellen.Count -eq 0) {
            Write-LetOp 'Er zijn nog geen modellen. Haal er een op met: ollama pull llama3.2'
        }
        else {
            Write-Ok ('Modellen: ' + ($modellen -join ', '))
        }
    }
    catch {
        Write-LetOp 'Kon de modellenlijst niet ophalen.'
    }
}
else {
    $ollamaExe = Get-Command ollama -ErrorAction SilentlyContinue
    $standaardPaden = @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'),
        (Join-Path $env:PROGRAMFILES 'Ollama\ollama.exe')
    )
    $geinstalleerd = ($null -ne $ollamaExe) -or (@($standaardPaden | Where-Object { Test-Path $_ }).Count -gt 0)

    if ($geinstalleerd) {
        Write-LetOp 'Ollama lijkt geïnstalleerd, maar draait niet.'
        Write-Host '        Start Ollama (het icoon in de systeemvak of `ollama serve`) en daarna:' -ForegroundColor DarkGray
        Write-Host '            ollama pull llama3.2' -ForegroundColor DarkGray
    }
    else {
        Write-LetOp 'Ollama is niet geïnstalleerd.'
        Write-Host '        Installeer het met een van deze twee opties:' -ForegroundColor DarkGray
        Write-Host '            winget install --id Ollama.Ollama -e' -ForegroundColor DarkGray
        Write-Host '            of https://ollama.com/download' -ForegroundColor DarkGray
        Write-Host '        Daarna in een nieuw terminalvenster:' -ForegroundColor DarkGray
        Write-Host '            ollama pull llama3.2' -ForegroundColor DarkGray
        Write-Host '        De app start wel door; zonder model kan hij nog geen antwoorden geven.' -ForegroundColor DarkGray
    }
}

# ---------------------------------------------------------------- Backend

if (Test-PoortBezet $BackendPort) {
    throw "Poort $BackendPort is al in gebruik. Stop eerst .\stop.ps1 of kies -BackendPort."
}

Write-Stap "Backend starten op http://127.0.0.1:$BackendPort"
$backendLog = Join-Path $runDir 'backend.log'
$backendErr = Join-Path $runDir 'backend.err.log'
$stilleInvoer = Join-Path $runDir 'stdin.txt'
Remove-Item $backendLog, $backendErr -ErrorAction SilentlyContinue
if (-not (Test-Path $stilleInvoer)) {
    Set-Content -Path $stilleInvoer -Value '' -NoNewline
}

$backendArgs = @(
    '-m', 'uvicorn', 'app.main:app',
    '--host', '127.0.0.1',
    '--port', "$BackendPort"
)
if (-not $NoReload) {
    # Alleen de app-map volgen: .venv en chat.db hoeven geen herstart te geven.
    $backendArgs += '--reload', '--reload-dir', 'app'
}

$backendProcess = Start-Process -FilePath $venvPython -ArgumentList $backendArgs `
    -WorkingDirectory $backend -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput $backendLog -RedirectStandardError $backendErr `
    -RedirectStandardInput $stilleInvoer

$backendReady = $false
for ($poging = 0; $poging -lt 60; $poging++) {
    if (Test-TcpPoort '127.0.0.1' $BackendPort) {
        $backendReady = $true
        break
    }
    Start-Sleep -Milliseconds 500
}

# Het venv-startproces kan verschillen van het proces dat daadwerkelijk luistert.
$backendPid = $backendProcess.Id
if ($backendReady) {
    $pids = Get-LuisterendePids $BackendPort
    if ($pids.Count -gt 0) {
        $backendPid = $pids[0]
    }
    Write-Ok "Backend draait (pid $backendPid)"
}
else {
    Write-LetOp 'De backend startte niet.'
    Show-LogStaart $backendErr
    Show-LogStaart $backendLog
}

# ---------------------------------------------------------------- Frontend

$frontendProcess = $null
$frontendPid = $null
$frontendReady = $false

if ($useFrontend) {
    if (Test-PoortBezet $FrontendPort) {
        throw "Poort $FrontendPort is al in gebruik. Stop eerst .\stop.ps1 of kies -FrontendPort."
    }

    Write-Stap "Frontend starten op http://localhost:$FrontendPort"
    $frontendLog = Join-Path $runDir 'frontend.log'
    $frontendErr = Join-Path $runDir 'frontend.err.log'
    Remove-Item $frontendLog, $frontendErr -ErrorAction SilentlyContinue

    $frontendArgs = @('run', 'dev', '--', '--port', "$FrontendPort")
    $vorigeNotifier = $env:npm_config_update_notifier
    $env:npm_config_update_notifier = 'false'
    try {
        $frontendProcess = Start-Process -FilePath $npm.Source -ArgumentList $frontendArgs `
            -WorkingDirectory $frontend -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput $frontendLog -RedirectStandardError $frontendErr `
            -RedirectStandardInput $stilleInvoer
    }
    finally {
        if ($null -eq $vorigeNotifier) {
            Remove-Item Env:\npm_config_update_notifier -ErrorAction SilentlyContinue
        }
        else {
            $env:npm_config_update_notifier = $vorigeNotifier
        }
    }

    for ($poging = 0; $poging -lt 80; $poging++) {
        if (Test-TcpPoort '127.0.0.1' $FrontendPort) {
            $frontendReady = $true
            break
        }
        Start-Sleep -Milliseconds 500
    }

    if ($frontendReady) {
        $pids = Get-LuisterendePids $FrontendPort
        $frontendPid = $frontendProcess.Id
        if ($pids.Count -gt 0) {
            $frontendPid = $pids[0]
        }
        Write-Ok "Frontend draait (pid $frontendPid)"
    }
    else {
        Write-LetOp 'De frontend startte niet.'
        Show-LogStaart $frontendErr
        Show-LogStaart $frontendLog
    }
}

# ---------------------------------------------------------------- Afronden

$pids = [ordered]@{
    gestart  = (Get-Date).ToString('s')
    backend  = $null
    frontend = $null
}
if ($backendReady) {
    $pids.backend = @{ pid = $backendPid; port = $BackendPort }
}
if ($frontendReady) {
    $pids.frontend = @{ pid = $frontendPid; port = $FrontendPort }
}
$pids | ConvertTo-Json -Depth 4 | Set-Content -Path (Join-Path $runDir 'pids.json') -Encoding UTF8

Write-Host ""
if ($backendReady -and (-not $useFrontend -or $frontendReady)) {
    Write-Host 'De app draait.' -ForegroundColor Green
}
else {
    Write-Host 'De app is niet volledig gestart; zie de meldingen hierboven.' -ForegroundColor Yellow
}

if ($useFrontend -and $frontendReady) {
    Write-Host "  App:              http://localhost:$FrontendPort"
}
if ($backendReady) {
    Write-Host "  API-documentatie: http://127.0.0.1:$BackendPort/docs"
}
Write-Host '  Logboeken:        .run\backend.log en .run\frontend.log'
Write-Host '  Stoppen:          .\stop.cmd'
Write-Host ''

if ($useFrontend -and $frontendReady -and -not $NoBrowser) {
    Start-Process "http://localhost:$FrontendPort"
}
