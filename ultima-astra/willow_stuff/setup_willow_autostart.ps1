$root = "C:\Users\tyoft\OS3\aipi-lite-flash"
$startup = [Environment]::GetFolderPath("Startup")
$lnk = Join-Path $startup "Willow Relay.lnk"
$cmd = Join-Path $root "start_willow_relay.cmd"

$ws = New-Object -ComObject WScript.Shell
$sc = $ws.CreateShortcut($lnk)
$sc.TargetPath = $cmd
$sc.WorkingDirectory = $root
$sc.WindowStyle = 7
$sc.Description = "Start Willow relay at login"
$sc.Save()
Write-Output "shortcut=$lnk"
Write-Output "target=$cmd"

Get-CimInstance Win32_Process |
    Where-Object { $_.Name -match "python" -and $_.CommandLine -match "relay\.py" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Start-Sleep -Seconds 1

Start-Process -FilePath $lnk
Start-Sleep -Seconds 3

try {
    $h = Invoke-RestMethod "http://127.0.0.1:8088/health" -TimeoutSec 5
    Write-Output "health_ok=$($h.ok) model=$($h.model)"
} catch {
    Write-Output "health_failed=$($_.Exception.Message)"
}
