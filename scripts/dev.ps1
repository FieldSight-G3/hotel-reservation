<#
.SYNOPSIS
    Start the local development environment: Postgres, the Django API and the Vue frontend.

.DESCRIPTION
    1. Starts Postgres with docker compose and waits until it is healthy.
    2. Creates backend/.env from .env.example if it is missing.
    3. Installs backend (uv) and frontend (npm) dependencies.
    4. Applies database migrations.
    5. Opens the API and the frontend in two new PowerShell windows.
    6. Opens http://localhost:5173 in your browser when it is ready.

    Close the two windows to stop the servers. Stop the database with
    `docker compose stop` (keeps data) or `docker compose down -v` (wipes it).

    In VS Code, prefer the "Willow: dev" task (Ctrl+Shift+B): it runs this
    script with -SetupOnly, then starts both servers in VS Code's terminal panel.

.PARAMETER SkipInstall
    Skip `uv sync` and `npm install` (faster when nothing changed).

.PARAMETER NoBrowser
    Don't open the browser.

.PARAMETER SetupOnly
    Do steps 1-4 only: don't open server windows or the browser.

.EXAMPLE
    .\scripts\dev.ps1

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\scripts\dev.ps1 -SkipInstall
#>
[CmdletBinding()]
param(
    [switch]$SkipInstall,
    [switch]$NoBrowser,
    [switch]$SetupOnly
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'

function Write-Step([string]$message) {
    Write-Host "==> $message" -ForegroundColor Cyan
}

function Assert-Tool([string]$name, [string]$hint) {
    if (-not (Get-Command $name -ErrorAction SilentlyContinue)) {
        throw "'$name' was not found. $hint"
    }
}

function Invoke-Native([string]$what, [scriptblock]$command) {
    & $command
    if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)." }
}

function Test-PortInUse([int]$port) {
    [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
}

Assert-Tool 'docker' 'Install Docker Desktop and make sure it is running.'
Assert-Tool 'uv' 'Install uv: https://docs.astral.sh/uv/'
Assert-Tool 'npm' 'Install Node.js 22.18+ or 24.12+.'

foreach ($port in 8000, 5173) {
    if (Test-PortInUse $port) {
        throw "Port $port is already in use. Close the other server (or its window) and run this again."
    }
}

Write-Step 'Starting Postgres (localhost:5433)'
Push-Location $root
try {
    Invoke-Native 'docker compose up' { docker compose up -d --wait }
}
finally {
    Pop-Location
}

$envFile = Join-Path $backend '.env'
if (-not (Test-Path $envFile)) {
    Write-Step 'Creating backend/.env from .env.example'
    Copy-Item (Join-Path $backend '.env.example') $envFile
}

Push-Location $backend
try {
    if (-not $SkipInstall) {
        Write-Step 'Installing backend dependencies (uv sync)'
        Invoke-Native 'uv sync' { uv sync }
    }
    Write-Step 'Applying database migrations'
    Invoke-Native 'migrate' { uv run python manage.py migrate }
}
finally {
    Pop-Location
}

if (-not $SkipInstall) {
    Write-Step 'Installing frontend dependencies (npm install)'
    Push-Location $frontend
    try {
        Invoke-Native 'npm install' { npm install --no-fund --no-audit }
    }
    finally {
        Pop-Location
    }
}

if ($SetupOnly) {
    Write-Host ''
    Write-Host 'Setup done. Starting the servers...' -ForegroundColor Green
    return
}

Write-Step 'Starting the API (http://localhost:8000) in a new window'
Start-Process powershell -WorkingDirectory $backend -ArgumentList @(
    '-NoExit', '-Command',
    "`$Host.UI.RawUI.WindowTitle = 'Willow API :8000'; uv run python manage.py runserver"
)

Write-Step 'Starting the frontend (http://localhost:5173) in a new window'
Start-Process powershell -WorkingDirectory $frontend -ArgumentList @(
    '-NoExit', '-Command',
    "`$Host.UI.RawUI.WindowTitle = 'Willow frontend :5173'; npm run dev"
)

if (-not $NoBrowser) {
    Write-Step 'Waiting for the frontend to come up'
    $deadline = (Get-Date).AddSeconds(60)
    while (-not (Test-PortInUse 5173) -and (Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 500
    }
    if (Test-PortInUse 5173) {
        Start-Process 'http://localhost:5173'
    }
    else {
        Write-Warning 'The frontend did not start within 60 seconds. Check the "Willow frontend" window.'
    }
}

Write-Host ''
Write-Host 'Ready:' -ForegroundColor Green
Write-Host '  App           http://localhost:5173'
Write-Host '  API docs      http://localhost:8000/api/docs/'
Write-Host '  Django admin  http://localhost:8000/admin/'
Write-Host ''
Write-Host 'Close the two server windows to stop them. Stop the database with: docker compose stop'
