<#
.SYNOPSIS
  Once, as administrator: lets phones on the same PRIVATE network reach the demo on port 80.

.DESCRIPTION
  Windows Firewall blocks connections from other devices by default. This adds ONE rule:

    Allow  inbound TCP port 80
    only   on networks Windows calls "Private" (your home Wi-Fi or your own hotspot),
    only   from devices on the same local network (RemoteAddress LocalSubnet).

  On "Public" networks (cafes, campus guest Wi-Fi) port 80 stays blocked, and nothing
  listens on port 80 anyway unless the demo is running (scripts\demo-start.ps1).

  Run in a PowerShell window opened with "Run as administrator", in the project folder:
    powershell -ExecutionPolicy Bypass -File scripts\demo-firewall.ps1

  Remove the rule again after the viva:
    powershell -ExecutionPolicy Bypass -File scripts\demo-firewall.ps1 -Remove

.PARAMETER Remove
  Delete the rule instead of adding it.
#>
#Requires -RunAsAdministrator
param([switch]$Remove)

$ErrorActionPreference = 'Stop'
$name = 'CB-DEWS demo (HTTP port 80, private networks only)'

# Delete an older copy first, so running this twice never makes two rules.
Get-NetFirewallRule -DisplayName $name -ErrorAction SilentlyContinue | Remove-NetFirewallRule

if ($Remove) {
    Write-Host "Removed the firewall rule '$name'." -ForegroundColor Green
    return
}

New-NetFirewallRule -DisplayName $name `
    -Description 'CB-DEWS Nepal viva demo: nginx in Docker on port 80. Added by scripts/demo-firewall.ps1.' `
    -Direction Inbound -Action Allow -Protocol TCP -LocalPort 80 `
    -Profile Private -RemoteAddress LocalSubnet | Out-Null
Write-Host "Added the firewall rule '$name'." -ForegroundColor Green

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
