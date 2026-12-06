<#
.SYNOPSIS
    Start the Parley app locally: Python backend + Vite frontend.

.DESCRIPTION
    Checks Python and Node, creates the virtual environment and node_modules
    if needed, warns when Ollama is not running and then starts the servers
    in the background. Logs are written to the .run folder.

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

function Write-Step([string]$text) {
    Write-Host ""
    Write-Host "==> $text" -ForegroundColor Cyan
}

function Write-Ok([string]$text) {
    Write-Host "    $text" -ForegroundColor Green
}

function Write-Attention([string]$text) {
    Write-Host "    $text" -ForegroundColor Yellow
}

# Reads the processes listening on a port through netstat (more reliable
# than Get-NetTCPConnection, which is not available everywhere). Without
# `-p tcp` it also lists IPv6: Vite listens on [::1] only.
function Get-ListeningPids([int]$port) {
    $found = @()
    foreach ($line in (netstat -ano)) {
        if ($line -match ('^\s*TCP\s+\S+:' + $port + '\s+\S+\s+LISTENING\s+(\d+)\s*$')) {
            $found += [int]$Matches[1]
        }
    }
    return @($found | Select-Object -Unique)
}

function Test-PortInUse([int]$port) {
    return (Get-ListeningPids $port).Count -gt 0
}

function Show-LogTail([string]$path) {
    if (-not (Test-Path $path)) {
        return
    }
    $lines = Get-Content $path -Tail 12 -ErrorAction SilentlyContinue
    if ($lines) {
        Write-Host '    Last lines of the log:' -ForegroundColor DarkGray
        foreach ($line in $lines) {
            Write-Host "      $line" -ForegroundColor DarkGray
        }
    }
}

function Test-OllamaRunning {
    try {
        $response = Invoke-WebRequest -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 3 -UseBasicParsing
        return $response.StatusCode -eq 200
    }
    catch {
        return $false
    }
}

# ---------------------------------------------------------------- Python

Write-Step 'Checking Python'
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    throw 'Python was not found. Install Python 3.11 or newer from https://python.org.'
}
Write-Ok (& $python.Source --version)

$venvPython = Join-Path $backend '.venv\Scripts\python.exe'
if (-not (Test-Path $venvPython)) {
    Write-Step 'Creating the virtual environment (backend/.venv)'
    & $python.Source -m venv (Join-Path $backend '.venv')
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not create the virtual environment. Try: python -m venv backend\.venv'
    }
    Write-Ok 'Created'
}

& $venvPython -c "import sys; sys.exit(sys.version_info < (3, 11))"
if ($LASTEXITCODE -ne 0) {
    throw 'Python 3.11 or newer is required. Install it and remove backend\.venv.'
}

# find_spec instead of import: a failed import writes a traceback to stderr,
# which Windows PowerShell turns into a terminating error here.
& $venvPython -c "import sys, importlib.util as u; sys.exit(not all(map(u.find_spec, ('fastapi', 'uvicorn', 'httpx', 'dotenv'))))"
if ($LASTEXITCODE -ne 0) {
    Write-Step 'Installing Python packages (one time, may take a while)'
    & $venvPython -m pip install --quiet --upgrade pip
    & $venvPython -m pip install --quiet -r (Join-Path $backend 'requirements.txt')
    if ($LASTEXITCODE -ne 0) {
        throw 'Installing the Python packages failed.'
    }
    Write-Ok 'Done'
}

# ---------------------------------------------------------------- Node

$useFrontend = -not $BackendOnly
$npm = $null
if ($useFrontend) {
    Write-Step 'Checking Node and the frontend'
    $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if (-not $npm) {
        throw 'npm was not found. Install Node.js 22 or newer from https://nodejs.org.'
    }
    Write-Ok (& $npm.Source --version)

    if (-not (Test-Path (Join-Path $frontend 'node_modules'))) {
        Write-Step 'Installing frontend packages (one time, may take a while)'
        Push-Location $frontend
        try {
            & $npm.Source install --no-audit --no-fund
            if ($LASTEXITCODE -ne 0) {
                throw 'Installing the frontend packages failed.'
            }
        }
        finally {
            Pop-Location
        }
        Write-Ok 'Done'
    }
}

# ---------------------------------------------------------------- Ollama

Write-Step 'Checking Ollama'
if (Test-OllamaRunning) {
    Write-Ok 'Ollama is reachable at http://127.0.0.1:11434'
    try {
        $tags = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 3
        $models = @($tags.models | ForEach-Object { $_.name })
        if ($models.Count -eq 0) {
            Write-Attention 'There are no models yet. Pull one with: ollama pull llama3.2'
        }
        else {
            Write-Ok ('Models: ' + ($models -join ', '))
        }
    }
    catch {
        Write-Attention 'Could not fetch the model list.'
    }
}
else {
    $ollamaExe = Get-Command ollama -ErrorAction SilentlyContinue
    $defaultPaths = @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'),
        (Join-Path $env:PROGRAMFILES 'Ollama\ollama.exe')
    )
    $installed = ($null -ne $ollamaExe) -or (@($defaultPaths | Where-Object { Test-Path $_ }).Count -gt 0)

    if ($installed) {
        Write-Attention 'Ollama seems to be installed, but is not running.'
        Write-Host '        Start Ollama (the system tray icon or `ollama serve`) and then:' -ForegroundColor DarkGray
        Write-Host '            ollama pull llama3.2' -ForegroundColor DarkGray
    }
    else {
        Write-Attention 'Ollama is not installed.'
        Write-Host '        Install it with one of these two options:' -ForegroundColor DarkGray
        Write-Host '            winget install --id Ollama.Ollama -e' -ForegroundColor DarkGray
        Write-Host '            or https://ollama.com/download' -ForegroundColor DarkGray
        Write-Host '        Then, in a new terminal window:' -ForegroundColor DarkGray
        Write-Host '            ollama pull llama3.2' -ForegroundColor DarkGray
        Write-Host '        The app will still start; without a model it cannot answer yet.' -ForegroundColor DarkGray
    }
}

# ---------------------------------------------------------------- Ports

# Check both before starting anything, so a busy port leaves nothing running.
if (Test-PortInUse $BackendPort) {
    throw "Port $BackendPort is already in use. Run .\stop.ps1 first or choose -BackendPort."
}
if ($useFrontend -and (Test-PortInUse $FrontendPort)) {
    throw "Port $FrontendPort is already in use. Run .\stop.ps1 first or choose -FrontendPort."
}

# ---------------------------------------------------------------- Backend

Write-Step "Starting the backend at http://127.0.0.1:$BackendPort"
$backendLog = Join-Path $runDir 'backend.log'
$backendErr = Join-Path $runDir 'backend.err.log'
$quietInput = Join-Path $runDir 'stdin.txt'
Remove-Item $backendLog, $backendErr -ErrorAction SilentlyContinue
if (-not (Test-Path $quietInput)) {
    Set-Content -Path $quietInput -Value '' -NoNewline
}

$backendArgs = @(
    '-m', 'uvicorn', 'app.main:app',
    '--host', '127.0.0.1',
    '--port', "$BackendPort"
)
if (-not $NoReload) {
    # Only watch the app folder: changes in .venv and chat.db need no restart.
    $backendArgs += '--reload', '--reload-dir', 'app'
}

$backendProcess = Start-Process -FilePath $venvPython -ArgumentList $backendArgs `
    -WorkingDirectory $backend -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput $backendLog -RedirectStandardError $backendErr `
    -RedirectStandardInput $quietInput

$backendReady = $false
for ($attempt = 0; $attempt -lt 60; $attempt++) {
    if (Test-PortInUse $BackendPort) {
        $backendReady = $true
        break
    }
    Start-Sleep -Milliseconds 500
}

# The venv launcher process can differ from the process that actually listens.
$backendPid = $backendProcess.Id
if ($backendReady) {
    $pids = Get-ListeningPids $BackendPort
    if ($pids.Count -gt 0) {
        $backendPid = $pids[0]
    }
    Write-Ok "Backend is running (pid $backendPid)"
}
else {
    Write-Attention 'The backend did not start.'
    Show-LogTail $backendErr
    Show-LogTail $backendLog
}

# ---------------------------------------------------------------- Frontend

$frontendProcess = $null
$frontendPid = $null
$frontendReady = $false

if ($useFrontend) {
    Write-Step "Starting the frontend at http://localhost:$FrontendPort"
    $frontendLog = Join-Path $runDir 'frontend.log'
    $frontendErr = Join-Path $runDir 'frontend.err.log'
    Remove-Item $frontendLog, $frontendErr -ErrorAction SilentlyContinue

    $frontendArgs = @('run', 'dev', '--', '--port', "$FrontendPort")
    $previousNotifier = $env:npm_config_update_notifier
    $env:npm_config_update_notifier = 'false'
    # vite.config.ts points its /api proxy at this port.
    $previousBackendPort = $env:PARLEY_BACKEND_PORT
    $env:PARLEY_BACKEND_PORT = "$BackendPort"
    try {
        $frontendProcess = Start-Process -FilePath $npm.Source -ArgumentList $frontendArgs `
            -WorkingDirectory $frontend -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput $frontendLog -RedirectStandardError $frontendErr `
            -RedirectStandardInput $quietInput
    }
    finally {
        if ($null -eq $previousNotifier) {
            Remove-Item Env:\npm_config_update_notifier -ErrorAction SilentlyContinue
        }
        else {
            $env:npm_config_update_notifier = $previousNotifier
        }
        # Assigning $null removes the variable again.
        $env:PARLEY_BACKEND_PORT = $previousBackendPort
    }

    for ($attempt = 0; $attempt -lt 80; $attempt++) {
        if (Test-PortInUse $FrontendPort) {
            $frontendReady = $true
            break
        }
        Start-Sleep -Milliseconds 500
    }

    if ($frontendReady) {
        $pids = Get-ListeningPids $FrontendPort
        $frontendPid = $frontendProcess.Id
        if ($pids.Count -gt 0) {
            $frontendPid = $pids[0]
        }
        Write-Ok "Frontend is running (pid $frontendPid)"
    }
    else {
        Write-Attention 'The frontend did not start.'
        Show-LogTail $frontendErr
        Show-LogTail $frontendLog
    }
}

# ---------------------------------------------------------------- Wrap up

$pids = [ordered]@{
    started  = (Get-Date).ToString('s')
    backend  = $null
    frontend = $null
}
if ($backendReady) {
    $pids.backend = @{ pid = $backendPid; port = $BackendPort }
}
# Also record a frontend that was started but is slow, so stop.ps1 finds it.
if ($frontendProcess) {
    if (-not $frontendReady) {
        $frontendPid = $frontendProcess.Id
    }
    $pids.frontend = @{ pid = $frontendPid; port = $FrontendPort }
}
$pids | ConvertTo-Json -Depth 4 | Set-Content -Path (Join-Path $runDir 'pids.json') -Encoding UTF8

Write-Host ""
if ($backendReady -and (-not $useFrontend -or $frontendReady)) {
    Write-Host 'The app is running.' -ForegroundColor Green
}
else {
    Write-Host 'The app did not start completely; see the messages above.' -ForegroundColor Yellow
}

if ($useFrontend -and $frontendReady) {
    Write-Host "  App:       http://localhost:$FrontendPort"
}
if ($backendReady) {
    Write-Host "  API docs:  http://127.0.0.1:$BackendPort/docs"
}
Write-Host '  Logs:      .run\backend.log and .run\frontend.log'
Write-Host '  Stop:      .\stop.cmd'
Write-Host ''

if ($useFrontend -and $frontendReady -and -not $NoBrowser) {
    Start-Process "http://localhost:$FrontendPort"
}
