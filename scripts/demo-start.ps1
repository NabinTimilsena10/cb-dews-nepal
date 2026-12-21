<#
.SYNOPSIS
  Starts the "laptop over Wi-Fi" demo of CB-DEWS Nepal.

.DESCRIPTION
  1. Finds the laptop's address on the local network: the Windows Mobile Hotspot
     (192.168.137.1) if it is on, otherwise the Wi-Fi card's address.
  2. Writes .env.demo (ignored by Git): the addresses Django must accept
     (ALLOWED_HOSTS, CORS and CSRF trusted origins).
  3. Builds the React website into web/dist-demo, calling the API on its own address.
  4. Starts Docker Compose with the "demo" profile: gunicorn + nginx on port 80.
  5. Checks http://<laptop-ip>/api/health/, the website, that the Celery worker and beat
     (the 15-minute weather download) are running; downloads the weather once straight
     away and updates the risk levels (refresh_weather; a clear warning if there is no
     internet); then shows when data was last downloaded.
  6. Prints the addresses and a QR code (also saved as demo-out/server-qr.png) for the
     mobile app's Settings > Advanced > Scan QR code.

  Run from the project folder:
    powershell -ExecutionPolicy Bypass -File scripts\demo-start.ps1
  Stop with scripts\demo-stop.ps1. Full instructions: docs\demo-runbook.md

.PARAMETER Ip
  Use this IPv4 address instead of detecting one (e.g. -Ip 192.168.1.95).

.PARAMETER SkipWebBuild
  Do not rebuild the website (use the web/dist-demo built last time).
#>
param(
    [string]$Ip,
    [switch]$SkipWebBuild
)

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$hotspotIp = '192.168.137.1' # Windows Mobile Hotspot always gives the laptop this address
$firewallRule = 'CB-DEWS demo (HTTP port 80, private networks only)'
$hotspotRule = 'CB-DEWS demo (HTTP port 80, Windows Mobile Hotspot only)'

function Test-PrivateIPv4([string]$address) {
    # Only addresses of private local networks (RFC 1918), never a public internet address.
    return $address -match '^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.)'
}

function Find-LanAddresses {
    # Real network cards only: not Docker/WSL/VM virtual cards, not "no network" 169.254.x.x.
    Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object {
            (Test-PrivateIPv4 $_.IPAddress) -and
            $_.InterfaceAlias -notmatch 'vEthernet|WSL|Docker|VirtualBox|VMware|Loopback|Bluetooth' -and
            $_.AddressState -eq 'Preferred'
        }
}

function Invoke-Native([string]$what, [scriptblock]$command) {
    & $command
    if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)." }
}

Push-Location $root
try {
    # --- 1. The laptop's address ---------------------------------------------------------
    $found = @(Find-LanAddresses)
    if ($Ip) {
        if (-not (Test-PrivateIPv4 $Ip)) { throw "$Ip is not a private local network address." }
        $chosen = $Ip
        $why = 'given with -Ip'
    } elseif ($found | Where-Object IPAddress -eq $hotspotIp) {
        $chosen = $hotspotIp
        $why = 'Windows Mobile Hotspot is on: phones connect to the laptop itself'
    } elseif ($wifi = $found | Where-Object InterfaceAlias -match 'Wi-?Fi|Wireless|WLAN' | Select-Object -First 1) {
        $chosen = $wifi.IPAddress
        $why = "Wi-Fi card ($($wifi.InterfaceAlias))"
    } elseif ($found) {
        $chosen = $found[0].IPAddress
        $why = "network card $($found[0].InterfaceAlias)"
    } else {
        throw 'No Wi-Fi or hotspot address found. Connect to a Wi-Fi network or turn on Mobile Hotspot, then run this again.'
    }
    Write-Host "Laptop address: $chosen ($why)" -ForegroundColor Cyan

    # Every current LAN address is accepted, so phones on the Wi-Fi AND on the hotspot work.
    $hosts = @($chosen) + @($found | ForEach-Object IPAddress) | Select-Object -Unique
    $origins = ($hosts | ForEach-Object { "http://$_" }) -join ','

    # --- 2. .env.demo ----------------------------------------------------------------------
    $envDemo = @(
        "# Written by scripts/demo-start.ps1 on $(Get-Date -Format 'yyyy-MM-dd HH:mm'). Run the script again"
        '# instead of editing it. Ignored by Git. Used only by the demo profile in docker-compose.yml.'
        "DEMO_HOST=$chosen"
        "DEMO_ALLOWED_HOSTS=$($hosts -join ','),localhost,127.0.0.1"
        "DEMO_CORS_ALLOWED_ORIGINS=$origins"
        "DEMO_CSRF_TRUSTED_ORIGINS=$origins,http://localhost,http://127.0.0.1"
    )
    # ASCII without a byte-order mark, which Docker Compose would misread.
    [IO.File]::WriteAllLines((Join-Path $root '.env.demo'), $envDemo, (New-Object Text.ASCIIEncoding))
    Write-Host 'Wrote .env.demo'

    # Warnings that stop phones from connecting (the script continues; see the runbook).
    if ($chosen -eq $hotspotIp) {
        # The hotspot adapter has no network profile (it cannot be made Private) and Windows
        # treats it as Public, so it needs its own narrow rule (tested).
        if (-not (Get-NetFirewallRule -DisplayName $hotspotRule -ErrorAction SilentlyContinue)) {
            Write-Warning 'The Mobile Hotspot firewall rule is missing, so phones on the hotspot cannot connect. Once, as administrator: scripts\demo-firewall.ps1 -MobileHotspot'
        }
    }
    $iface = (Get-NetIPAddress -IPAddress $chosen -ErrorAction SilentlyContinue).InterfaceAlias
    $netProfile = if ($iface) { Get-NetConnectionProfile -InterfaceAlias $iface -ErrorAction SilentlyContinue }
    if ($netProfile -and $netProfile.NetworkCategory -ne 'Private') {
        Write-Warning "Windows treats the network '$($netProfile.Name)' ($iface) as $($netProfile.NetworkCategory). The firewall rule only opens port 80 on PRIVATE networks, so phones cannot connect. See docs\demo-runbook.md, 'Make the network Private'."
    }
    if ($chosen -ne $hotspotIp -and -not (Get-NetFirewallRule -DisplayName $firewallRule -ErrorAction SilentlyContinue)) {
        Write-Warning 'The firewall rule is missing. Once, as administrator: scripts\demo-firewall.ps1'
    }

    # --- 3. The website --------------------------------------------------------------------
    if (-not $SkipWebBuild) {
        Write-Host 'Building the website (web/dist-demo)...' -ForegroundColor Cyan
        Push-Location (Join-Path $root 'web')
        $oldApiBase = $env:VITE_API_BASE_URL
        try {
            if (-not (Test-Path node_modules)) { Invoke-Native 'npm ci' { npm ci } }
            # "/" = call the API on the same address the page came from (nginx sends it on).
            $env:VITE_API_BASE_URL = '/'
            Invoke-Native 'Website build' { npm run build -- --outDir dist-demo }
        } finally {
            $env:VITE_API_BASE_URL = $oldApiBase
            Pop-Location
        }
    }
    if (-not (Test-Path (Join-Path $root 'web/dist-demo/index.html'))) {
        throw 'web/dist-demo/index.html is missing. Run without -SkipWebBuild.'
    }

    # --- 4. Docker Compose -----------------------------------------------------------------
    Write-Host 'Starting the containers (demo profile)...' -ForegroundColor Cyan
    # All services: database, Redis, worker (sends pushes, runs downloads), beat (the
    # timetable: Open-Meteo every 15 minutes), plus gunicorn and nginx. worker and beat are
    # named on purpose: the demo needs them. There is only ONE beat, shared with development;
    # a second one would queue every scheduled job twice.
    $demoServices = 'db', 'redis', 'backend', 'worker', 'beat', 'demo-backend', 'demo-web'
    Invoke-Native 'docker compose up' {
        docker compose --env-file .env --env-file .env.demo --profile demo up -d --build --quiet-pull @demoServices
    }

    # --- 5. Check it works -----------------------------------------------------------------
    $base = "http://$chosen"
    Write-Host "Checking $base/api/health/ ..." -ForegroundColor Cyan
    $health = $null
    for ($i = 0; $i -lt 30 -and -not $health; $i++) {
        try {
            $health = Invoke-RestMethod -Uri "$base/api/health/" -TimeoutSec 5
        } catch {
            Start-Sleep -Seconds 2
        }
    }
    if (-not $health -or $health.status -ne 'ok') {
        throw "No healthy answer from $base/api/health/. Look at: docker compose logs demo-backend demo-web"
    }
    Write-Host "  API: ok (database $($health.database), PostGIS $($health.postgis_version))" -ForegroundColor Green
    $page = Invoke-WebRequest -Uri "$base/" -UseBasicParsing -TimeoutSec 10
    if ($page.Content -notmatch 'id="root"') { throw "$base/ did not return the website." }
    Write-Host '  Website: ok' -ForegroundColor Green

    # Background jobs: without the worker no push is sent; without beat no new weather data.
    $running = @(docker compose --profile demo ps --status running --services)
    foreach ($service in 'worker', 'beat') {
        if ($running -contains $service) {
            Write-Host "  $($service): running" -ForegroundColor Green
        } else {
            Write-Warning "The $service container is not running. Look at: docker compose logs $service"
        }
    }

    # Download the weather NOW and update the risk levels, so the demo never starts with old
    # data or UNKNOWN levels (e.g. after the laptop was asleep). Same as the 15-minute job,
    # but straight away; it prints the download result and the level of each pilot ward.
    Write-Host 'Downloading the latest weather (Open-Meteo) and updating the risk levels...' -ForegroundColor Cyan
    docker compose --profile demo exec -T demo-backend python manage.py refresh_weather
    if ($LASTEXITCODE -ne 0) {
        Write-Warning ('The weather download did not work (reason above). The risk levels use older data and turn UNKNOWN (grey) in the app and on the website once it is 2 hours old. ' +
            'Check that the laptop has internet (open https://open-meteo.com in a browser), then run: ' +
            'docker compose exec backend python manage.py refresh_weather. ' +
            'The demo still works; beat also tries again every 15 minutes.')
    }

    # Last weather download (the same time the website shows as "Last data update").
    $risk = Invoke-RestMethod -Uri "$base/api/risk/current/" -TimeoutSec 10
    if (-not $risk.last_updated) {
        Write-Warning 'No weather data has been downloaded yet. beat starts a download every 15 minutes (needs internet).'
    } else {
        $last = [DateTimeOffset]::Parse($risk.last_updated).ToLocalTime()
        $minutes = [int]((Get-Date) - $last.LocalDateTime).TotalMinutes
        $text = "  Last weather download (Open-Meteo, every 15 min): $($last.ToString('yyyy-MM-dd HH:mm')) ($minutes min ago)"
        if ($minutes -gt 30) {
            Write-Warning "$text. That is late: is the internet working? Look at: docker compose logs worker beat"
        } else {
            Write-Host $text -ForegroundColor Green
        }
    }

    # --- 6. Addresses and QR code ----------------------------------------------------------
    $qrFile = Join-Path $root 'demo-out\server-qr.png'
    Write-Host ''
    Write-Host 'CB-DEWS Nepal demo is running' -ForegroundColor Green
    Write-Host "  Website (public pages): $base/"
    Write-Host "  Authority dashboard:    $base/dashboard"
    Write-Host "  Django admin:           $base/admin/"
    Write-Host "  API health:             $base/api/health/"
    Write-Host "  Mobile app server:      $base   (Settings > Advanced > Scan QR code)"
    Write-Host ''
    Invoke-Native 'QR code' { node (Join-Path $root 'web\scripts\demo-qr.ts') $base $qrFile }
    Write-Host ''
    Write-Host 'Stop the demo with: scripts\demo-stop.ps1'
} finally {
    Pop-Location
}
