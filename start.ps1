<#
.SYNOPSIS
    One-line launcher for the Online Code Judge Platform (Docker Compose + Local fallback).

.EXAMPLE
    .\start.ps1          # Starts Docker Desktop (if needed), builds/starts compose stack, migrates & seeds
    .\start.ps1 -Demo    # Same, using --mode demo seeder
    .\start.ps1 -Local   # Starts local FastAPI (SQLite) + Next.js dev servers without Docker
    .\start.ps1 -Stop    # Stops Docker Compose services and any local dev servers on ports 3000/8000
#>
param(
    [switch]$Local,
    [switch]$Demo,
    [switch]$Stop
)

$ErrorActionPreference = "Stop"
$RootDir = $PSScriptRoot
Set-Location $RootDir

function Test-DockerReady {
    $cmd = Get-Command docker -ErrorAction SilentlyContinue
    if (-not $cmd) { return $false }
    try {
        $null = & docker info --format "{{.ServerVersion}}" 2>$null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    }
}

function Stop-PortProcesses {
    param([int[]]$Ports)
    foreach ($port in $Ports) {
        try {
            $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
            if ($conns) {
                $procIds = $conns | Select-Object -ExpandProperty OwningProcess -Unique
                foreach ($procId in $procIds) {
                    if ($procId -gt 0) {
                        Write-Host "Stopping process PID $procId on port $port..." -ForegroundColor Yellow
                        Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
                    }
                }
            }
        } catch {
            # Ignore if no listener or insufficient permission
        }
    }
}

function Wait-HttpOk {
    param(
        [string]$Url,
        [int]$TimeoutSeconds = 45
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
            if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 400) {
                return $true
            }
        } catch {
            Start-Sleep -Seconds 2
        }
    }
    return $false
}

if ($Stop) {
    Write-Host "Stopping Online Code Judge services..." -ForegroundColor Cyan
    Stop-PortProcesses -Ports @(3000, 8000)
    if (Test-DockerReady) {
        & docker compose down
    }
    Write-Host "All services stopped." -ForegroundColor Green
    exit 0
}

# Ensure .env exists
$envPath = Join-Path $RootDir ".env"
$envExamplePath = Join-Path $RootDir ".env.example"
if (-not (Test-Path $envPath)) {
    Copy-Item $envExamplePath $envPath
    Write-Host "Created .env from .env.example. Set ADMIN_PASSWORD in .env, then re-run .\start.ps1." -ForegroundColor Yellow
    exit 1
}

# Load ADMIN_EMAIL / ADMIN_PASSWORD / DEMO_USER_PASSWORD without echoing secrets
$envVars = @{}
Get-Content $envPath | ForEach-Object {
    $line = $_.Trim()
    if ($line -and -not $line.StartsWith("#") -and $line.Contains("=")) {
        $parts = $line -split "=", 2
        $envVars[$parts[0].Trim()] = $parts[1].Trim()
    }
}

if (-not $envVars["ADMIN_PASSWORD"]) {
    Write-Host "ERROR: ADMIN_PASSWORD is empty in .env. Please set it before starting." -ForegroundColor Red
    exit 1
}

$seedMode = if ($Demo) { "demo" } else { "essentials" }
$useDocker = -not $Local

if ($useDocker) {
    if (-not (Test-DockerReady)) {
        $dockerExeCandidates = @(
            (Join-Path $env:LOCALAPPDATA "Programs\DockerDesktop\Docker Desktop.exe"),
            "C:\Program Files\Docker\Docker\Docker Desktop.exe"
        )
        $dockerExe = $dockerExeCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
        if ($dockerExe) {
            Write-Host "Starting Docker Desktop and waiting for engine..." -ForegroundColor Cyan
            Start-Process $dockerExe | Out-Null
            $deadline = (Get-Date).AddSeconds(75)
            while ((Get-Date) -lt $deadline) {
                if (Test-DockerReady) { break }
                Start-Sleep -Seconds 3
            }
        }
    }

    if (Test-DockerReady) {
        Write-Host "Docker Engine ready. Launching full compose stack (PostgreSQL + Redis + Mailpit + FastAPI + Next.js)..." -ForegroundColor Cyan
        Stop-PortProcesses -Ports @(3000, 8000)

        & docker compose up --build -d
        if ($LASTEXITCODE -ne 0) {
            Write-Host "ERROR: docker compose up failed." -ForegroundColor Red
            exit $LASTEXITCODE
        }

        Write-Host "Running database migrations..." -ForegroundColor Cyan
        & docker compose run --rm backend alembic upgrade head
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

        Write-Host "Seeding database (--mode $seedMode)..." -ForegroundColor Cyan
        & docker compose run --rm backend python -m app.seed --mode $seedMode
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

        $backendOk = Wait-HttpOk -Url "http://127.0.0.1:8000/health" -TimeoutSeconds 45
        $frontendOk = Wait-HttpOk -Url "http://127.0.0.1:3000/" -TimeoutSeconds 45
        $mailpitOk = Wait-HttpOk -Url "http://127.0.0.1:8025/" -TimeoutSeconds 20

        Write-Host ""
        Write-Host "=== Online Code Judge Platform Running (Docker Mode) ===" -ForegroundColor Green
        Write-Host "  App Home:     http://localhost:3000"
        Write-Host "  Admin Login:  http://localhost:3000/admin/login"
        Write-Host "  Backend API:  http://localhost:8000/health  (OK=$backendOk)"
        Write-Host "  Mailpit UI:   http://localhost:8025         (OK=$mailpitOk)"
        Write-Host "  Frontend OK:  $frontendOk"
        Write-Host "  Stop All:     .\start.ps1 -Stop"
        exit 0
    } else {
        Write-Host "WARNING: Docker Engine did not become ready in time. Falling back to local dev mode (SQLite, no Mailpit)..." -ForegroundColor Yellow
    }
}

# --- Local Fallback Mode (FastAPI + SQLite + Next.js) ---
Write-Host "Starting local dev servers (SQLite + FastAPI :8000 + Next.js :3000)..." -ForegroundColor Cyan
Stop-PortProcesses -Ports @(3000, 8000)

$backendDir = Join-Path $RootDir "backend"
$frontendDir = Join-Path $RootDir "frontend"
$venvPython = Join-Path $backendDir ".venv\Scripts\python.exe"
$venvAlembic = Join-Path $backendDir ".venv\Scripts\alembic.exe"
$venvUvicorn = Join-Path $backendDir ".venv\Scripts\uvicorn.exe"

if (-not (Test-Path $venvPython)) {
    Write-Host "ERROR: backend\.venv not found. Create it and install backend\requirements.txt first." -ForegroundColor Red
    exit 1
}

$env:DATABASE_URL = "sqlite:///./ocj_dev.db"
$env:REDIS_URL = ""
$env:EMAIL_TRANSPORT = "fake"
$env:COOKIE_SECURE = "false"
$env:ADMIN_EMAIL = if ($envVars["ADMIN_EMAIL"]) { $envVars["ADMIN_EMAIL"] } else { "admin@ocj.example.com" }
$env:ADMIN_PASSWORD = $envVars["ADMIN_PASSWORD"]
if ($envVars["DEMO_USER_PASSWORD"]) { $env:DEMO_USER_PASSWORD = $envVars["DEMO_USER_PASSWORD"] }

Push-Location $backendDir
try {
    & $venvAlembic upgrade head
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $venvPython -m app.seed --mode $seedMode
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Pop-Location
}

$backendOut = Join-Path $backendDir ".local_backend.log"
$backendErr = Join-Path $backendDir ".local_backend.err.log"
$frontendOut = Join-Path $frontendDir ".local_frontend.log"
$frontendErr = Join-Path $frontendDir ".local_frontend.err.log"

Start-Process -FilePath $venvUvicorn `
    -ArgumentList "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $backendDir `
    -WindowStyle Hidden `
    -RedirectStandardOutput $backendOut `
    -RedirectStandardError $backendErr | Out-Null

$env:BACKEND_INTERNAL_URL = "http://127.0.0.1:8000"
Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory $frontendDir `
    -WindowStyle Hidden `
    -RedirectStandardOutput $frontendOut `
    -RedirectStandardError $frontendErr | Out-Null

$backendOk = Wait-HttpOk -Url "http://127.0.0.1:8000/health" -TimeoutSeconds 30
$frontendOk = Wait-HttpOk -Url "http://127.0.0.1:3000/" -TimeoutSeconds 45

Write-Host ""
Write-Host "=== Online Code Judge Platform Running (Local Mode) ===" -ForegroundColor Green
Write-Host "  App Home:     http://localhost:3000          (OK=$frontendOk)"
Write-Host "  Admin Login:  http://localhost:3000/admin/login"
Write-Host "  Backend API:  http://localhost:8000/health   (OK=$backendOk)"
Write-Host "  FastAPI Docs: http://localhost:8000/api/docs"
Write-Host "  Mailpit:      Not available in local fallback (requires Docker Desktop)"
Write-Host "  Stop All:     .\start.ps1 -Stop"
