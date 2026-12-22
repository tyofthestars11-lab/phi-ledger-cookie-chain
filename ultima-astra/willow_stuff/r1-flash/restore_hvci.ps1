$ErrorActionPreference = "Stop"
$key = "HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity"
Set-ItemProperty -Path $key -Name Enabled -Type DWord -Value 1
Write-Output ("HVCI Enabled = " + (Get-ItemProperty -Path $key -Name Enabled).Enabled)
