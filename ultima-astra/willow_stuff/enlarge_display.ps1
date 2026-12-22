param(
    [int]$Width = 1600,
    [int]$Height = 900,
    [int]$IconSize = 56,
    [int]$CursorSize = 40
)

$src = @"
using System;
using System.Runtime.InteropServices;

public class DisplayScale {
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Ansi)]
    public struct DEVMODE {
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string dmDeviceName;
        public short dmSpecVersion;
        public short dmDriverVersion;
        public short dmSize;
        public short dmDriverExtra;
        public int dmFields;
        public int dmPositionX;
        public int dmPositionY;
        public int dmDisplayOrientation;
        public int dmDisplayFixedOutput;
        public short dmColor;
        public short dmDuplex;
        public short dmYResolution;
        public short dmTTOption;
        public short dmCollate;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string dmFormName;
        public short dmLogPixels;
        public int dmBitsPerPel;
        public int dmPelsWidth;
        public int dmPelsHeight;
        public int dmDisplayFlags;
        public int dmDisplayFrequency;
        public int dmICMMethod;
        public int dmICMIntent;
        public int dmMediaType;
        public int dmDitherType;
        public int dmReserved1;
        public int dmReserved2;
        public int dmPanningWidth;
        public int dmPanningHeight;
    }

    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern uint GetDpiForSystem();
    [DllImport("user32.dll", CharSet = CharSet.Ansi)] public static extern bool EnumDisplaySettings(string deviceName, int modeNum, ref DEVMODE devMode);
    [DllImport("user32.dll", CharSet = CharSet.Ansi)] public static extern int ChangeDisplaySettingsEx(string deviceName, ref DEVMODE devMode, IntPtr hwnd, uint flags, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool SystemParametersInfo(uint action, uint param, IntPtr vparam, uint winIni);

    public static string SetResolution(int width, int height) {
        DEVMODE dm = new DEVMODE();
        dm.dmSize = (short)Marshal.SizeOf(typeof(DEVMODE));
        DEVMODE best = new DEVMODE();
        int bestFreq = 0;
        bool found = false;
        for (int i = 0; EnumDisplaySettings(null, i, ref dm); i++) {
            if (dm.dmPelsWidth == width && dm.dmPelsHeight == height && dm.dmBitsPerPel == 32) {
                if (!found || dm.dmDisplayFrequency > bestFreq) {
                    best = dm;
                    bestFreq = dm.dmDisplayFrequency;
                    found = true;
                }
            }
        }
        if (!found) return "not-found";
        best.dmFields |= 0x00080000 | 0x00100000; // DM_PELSWIDTH | DM_PELSHEIGHT
        int test = ChangeDisplaySettingsEx(null, ref best, IntPtr.Zero, 0x00000002, IntPtr.Zero); // CDS_TEST
        if (test != 0) return "test-failed:" + test;
        int result = ChangeDisplaySettingsEx(null, ref best, IntPtr.Zero, 0x00000001, IntPtr.Zero); // CDS_UPDATEREGISTRY
        if (result != 0) return "apply-failed:" + result;
        return "ok:" + width + "x" + height + "@" + bestFreq + "Hz";
    }

    public static void ReloadCursors() {
        SystemParametersInfo(0x0057, 0, IntPtr.Zero, 0x0002); // SPI_SETCURSORS, SPIF_SENDCHANGE
    }

    public static void ReloadSettings() {
        SystemParametersInfo(0x001A, 0, IntPtr.Zero, 0x0002); // SPI_SETTINGCHANGE, SPIF_SENDCHANGE
    }
}
"@

Add-Type -TypeDefinition $src
[void][DisplayScale]::SetProcessDPIAware()

$iconKey = "HKCU:\Software\Microsoft\Windows\Shell\Bags\1\Desktop"
if (-not (Test-Path $iconKey)) {
    New-Item -Path $iconKey -Force | Out-Null
}

Set-ItemProperty -Path $iconKey -Name IconSize -Type DWord -Value $IconSize
Set-ItemProperty -Path "HKCU:\Control Panel\Cursors" -Name CursorBaseSize -Type DWord -Value $CursorSize
[void][DisplayScale]::ReloadCursors()
[void][DisplayScale]::ReloadSettings()

$resolution = [DisplayScale]::SetResolution($Width, $Height)
Write-Output ("resolution=" + $resolution)

if ($resolution -like "ok:*") {
    Start-Sleep -Milliseconds 800
    Stop-Process -Name explorer -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 1200
    if (-not (Get-Process explorer -ErrorAction SilentlyContinue)) {
        Start-Process explorer.exe
    }
    Start-Sleep -Seconds 2
}

Add-Type -AssemblyName System.Windows.Forms
$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
Write-Output ("now=" + $b.Width + "x" + $b.Height + " dpi=" + [DisplayScale]::GetDpiForSystem())
Write-Output ("icon=" + (Get-ItemProperty $iconKey).IconSize + " cursor=" + (Get-ItemProperty "HKCU:\Control Panel\Cursors").CursorBaseSize)
