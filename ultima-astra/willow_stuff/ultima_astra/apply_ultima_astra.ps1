$wall = "C:\Users\tyoft\Pictures\UltimaAstra\ultima-astra-phi.png"
if (-not (Test-Path $wall)) { throw "Wallpaper missing: $wall" }

Set-ItemProperty "HKCU:\Control Panel\Desktop" -Name WallPaper -Value $wall
Set-ItemProperty "HKCU:\Control Panel\Desktop" -Name WallpaperStyle -Value "10"
Set-ItemProperty "HKCU:\Control Panel\Desktop" -Name TileWallpaper -Value "0"

Add-Type @"
using System;
using System.Runtime.InteropServices;
public class Wallpaper {
    [DllImport("user32.dll", CharSet = CharSet.Auto)]
    public static extern int SystemParametersInfo(int uAction, int uParam, string lpvParam, int fuWinIni);
}
"@
[Wallpaper]::SystemParametersInfo(20, 0, $wall, 3) | Out-Null

# Keep the dark Astra Sky base.
$pers = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
Set-ItemProperty $pers -Name AppsUseLightTheme -Value 0 -Type DWord
Set-ItemProperty $pers -Name SystemUsesLightTheme -Value 0 -Type DWord
Set-ItemProperty $pers -Name EnableTransparency -Value 1 -Type DWord

# Astra gold accent (ABGR: FF 00 D7 FF = RGB 255,215,0).
$gold = [uint32]4278245375
$goldGlass = [uint32]3288389631
$dwm = "HKCU:\Software\Microsoft\Windows\DWM"
Set-ItemProperty $dwm -Name AccentColor -Value $gold -Type DWord
Set-ItemProperty $dwm -Name ColorizationColor -Value $goldGlass -Type DWord
Set-ItemProperty $dwm -Name ColorizationAfterglow -Value $goldGlass -Type DWord
$acc = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Accent"
if (Test-Path $acc) {
    Set-ItemProperty $acc -Name AccentColorMenu -Value $gold -Type DWord
}

Write-Output "wallpaper=$((Get-ItemProperty 'HKCU:\Control Panel\Desktop').WallPaper)"
Write-Output "accent=$((Get-ItemProperty $dwm).AccentColor)"
