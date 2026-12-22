param(
    [string]$R1IP = "10.0.0.44",
    [int]$Port = 5555
)
$ErrorActionPreference = "Continue"
$adb = Join-Path $PSScriptRoot "platform-tools\adb.exe"
$apk = Join-Path $PSScriptRoot "ultima_prima_atlas_sky.apk"
if (-not (Test-Path $apk)) {
    Write-Host "Missing APK: $apk" -ForegroundColor Red
    exit 1
}
$serial = "${R1IP}:${Port}"
Write-Host "Connecting to R1 over Wi-Fi at $serial ..."
& $adb connect $serial
& $adb devices -l
$state = (& $adb -s $serial get-state 2>&1 | Out-String).Trim()
if ($state -ne "device") {
    Write-Host ""
    Write-Host "R1 did not accept Wi-Fi ADB at $serial." -ForegroundColor Yellow
    Write-Host "On the R1, enable Developer options and ADB over Wi-Fi (or plug USB once and run 'adb tcpip 5555')."
    Write-Host "Then run this script again: .\install_ultima_wifi.ps1 -R1IP $R1IP"
    exit 2
}
Write-Host "Installing ultima_prima_atlas_sky.apk ..."
& $adb -s $serial install -r $apk
$installed = $LASTEXITCODE
if ($installed -ne 0) {
    Write-Host "Install failed with exit code $installed" -ForegroundColor Red
    exit $installed
}
& $adb -s $serial shell cmd package set-home-activity --user 0 com.tyree.ultima/.MainActivity
& $adb -s $serial shell am force-stop com.tyree.ultima
& $adb -s $serial shell monkey -p com.tyree.ultima -c android.intent.category.LAUNCHER 1
Write-Host "Prima Ultima updated on the R1 over Wi-Fi." -ForegroundColor Green
