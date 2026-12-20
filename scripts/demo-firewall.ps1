<#
.SYNOPSIS
  Once, as administrator: lets phones reach the demo on port 80 (Windows Firewall rules).

.DESCRIPTION
  Windows Firewall blocks connections from other devices by default. This script adds
  narrow "allow" rules for the demo, and nothing else:

  Default: the Wi-Fi rule
    Allow  inbound TCP port 80
    only   on networks Windows calls "Private" (your home Wi-Fi, or your phone's hotspot
           once you made that network Private),
    only   from devices on the same local network (RemoteAddress LocalSubnet).
    On "Public" networks (cafes, campus guest Wi-Fi) port 80 stays blocked.

  -MobileHotspot: the Windows Mobile Hotspot rule (phones connect to the LAPTOP's hotspot)
    Windows gives the hotspot adapter no network profile, so it cannot be made Private:
    its traffic is treated as Public and the Wi-Fi rule above never applies (tested).
    This rule therefore allows Public too, but only when ALL of these hold:
      inbound TCP port 80,
      arriving on a Wi-Fi Direct virtual adapter (the adapters Windows uses for the hotspot),
      sent to the laptop's hotspot address 192.168.137.1,
      from a device on the hotspot (192.168.137.0/24).
    A Public cafe or campus Wi-Fi uses the normal Wi-Fi adapter and other addresses, so it
    stays blocked.

  Nothing listens on port 80 anyway unless the demo is running (scripts\demo-start.ps1).

  Run in a PowerShell window opened with "Run as administrator", in the project folder:
    powershell -ExecutionPolicy Bypass -File scripts\demo-firewall.ps1                 (Wi-Fi rule)
    powershell -ExecutionPolicy Bypass -File scripts\demo-firewall.ps1 -MobileHotspot  (hotspot rule)
  Remove both rules again after the viva:
    powershell -ExecutionPolicy Bypass -File scripts\demo-firewall.ps1 -Remove

.PARAMETER MobileHotspot
  Add the Windows Mobile Hotspot rule (described above) instead of the Wi-Fi rule.

.PARAMETER Remove
  Delete both rules instead of adding one.
#>
#Requires -RunAsAdministrator
param(
    [switch]$MobileHotspot,
    [switch]$Remove
)

$ErrorActionPreference = 'Stop'
$wifiRule = 'CB-DEWS demo (HTTP port 80, private networks only)'
$hotspotRule = 'CB-DEWS demo (HTTP port 80, Windows Mobile Hotspot only)'
$description = 'CB-DEWS Nepal viva demo: nginx in Docker on port 80. Added by scripts/demo-firewall.ps1.'

if ($Remove) {
    foreach ($name in $wifiRule, $hotspotRule) {
        Get-NetFirewallRule -DisplayName $name -ErrorAction SilentlyContinue | Remove-NetFirewallRule
        Write-Host "Removed the firewall rule '$name' (if it existed)." -ForegroundColor Green
    }
    return
}

if ($MobileHotspot) {
    # The hotspot uses one of the "Microsoft Wi-Fi Direct Virtual Adapter" cards; which one
    # can differ, so the rule names all of them. They exist even while the hotspot is off.
    $adapters = @(Get-NetAdapter -IncludeHidden |
        Where-Object InterfaceDescription -like 'Microsoft Wi-Fi Direct Virtual Adapter*' |
        ForEach-Object Name)
    if ($adapters.Count -eq 0) {
        throw 'No Wi-Fi Direct virtual adapter found: this laptop cannot run Windows Mobile Hotspot.'
    }
    # Delete an older copy first, so running this twice never makes two rules.
    Get-NetFirewallRule -DisplayName $hotspotRule -ErrorAction SilentlyContinue | Remove-NetFirewallRule
    New-NetFirewallRule -DisplayName $hotspotRule -Description $description `
        -Direction Inbound -Action Allow -Protocol TCP -LocalPort 80 `
        -Profile Any -InterfaceAlias $adapters `
        -LocalAddress 192.168.137.1 -RemoteAddress 192.168.137.0/24 | Out-Null
    Write-Host "Added the firewall rule '$hotspotRule'." -ForegroundColor Green
    Write-Host "  Adapters: $($adapters -join ', ')"
    Write-Host '  Only TCP 80, to 192.168.137.1, from 192.168.137.0/24.'
    return
}

Get-NetFirewallRule -DisplayName $wifiRule -ErrorAction SilentlyContinue | Remove-NetFirewallRule
New-NetFirewallRule -DisplayName $wifiRule -Description $description `
    -Direction Inbound -Action Allow -Protocol TCP -LocalPort 80 `
    -Profile Private -RemoteAddress LocalSubnet | Out-Null
Write-Host "Added the firewall rule '$wifiRule'." -ForegroundColor Green

# The rule only helps if the network is Private. Show what Windows thinks each network is.
Write-Host ''
Write-Host 'Your networks now:'
Get-NetConnectionProfile | Format-Table InterfaceAlias, Name, NetworkCategory -AutoSize
$public = @(Get-NetConnectionProfile | Where-Object NetworkCategory -eq 'Public')
foreach ($net in $public) {
    Write-Warning "'$($net.Name)' ($($net.InterfaceAlias)) is Public, so phones on it cannot reach the demo."
    Write-Host "  If this is your own trusted Wi-Fi or hotspot, make it Private (still as administrator):"
    Write-Host "    Set-NetConnectionProfile -InterfaceAlias '$($net.InterfaceAlias)' -NetworkCategory Private"
    Write-Host "  or: Settings > Network & internet > Wi-Fi > $($net.Name) properties > Network profile type > Private"
}
