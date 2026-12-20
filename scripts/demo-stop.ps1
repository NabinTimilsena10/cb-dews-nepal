<#
.SYNOPSIS
  Stops the "laptop over Wi-Fi" demo: nginx (port 80) and gunicorn.

.DESCRIPTION
  The development services (database, Redis, backend on 127.0.0.1:8000, worker, beat)
  keep running, and no data is deleted. Port 80 is closed again as soon as nginx stops.

  Run from the project folder:
    powershell -ExecutionPolicy Bypass -File scripts\demo-stop.ps1
#>
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent

Push-Location $root
try {
    docker compose --profile demo stop demo-web demo-backend
    if ($LASTEXITCODE -ne 0) { throw "docker compose stop failed (exit code $LASTEXITCODE)." }
    Write-Host 'Demo stopped. Port 80 is closed. Development services are still running.' -ForegroundColor Green
} finally {
    Pop-Location
}
