$ErrorActionPreference = "Stop"
$key = "HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity"
Set-ItemProperty -Path $key -Name Enabled -Type DWord -Value 0
Write-Output ("HVCI Enabled = " + (Get-ItemProperty -Path $key -Name Enabled).Enabled)
$inf = "C:\Users\tyoft\OS3\aipi-lite-flash\willow_stuff\r1-flash\google_usb_driver\usb_driver\android_winusb.inf"
& pnputil.exe /add-driver $inf /install
Write-Output ("Google USB driver add exit = " + $LASTEXITCODE)
