# Capture the OpenFlowFrames window straight from its HWND.
# PrintWindow renders the window itself, so a window on top cannot spoil the shot
# (screen-grabbing did, and also cropped under DPI virtualisation).
#
#   powershell -File tools/shot.ps1 -Theme light -Out screenshots/MainInterface.png
#   powershell -File tools/shot.ps1 -Theme dark  -Out assets/renders/gui-dark.png
param(
    [ValidateSet("light", "dark")] [string]$Theme = "light",
    [string]$Out = "assets/renders/gui.png"
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

& venv\Scripts\python.exe -c "from core import settings; settings.save({'theme': '$Theme'})" | Out-Null

Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;using System.Runtime.InteropServices;
public class PW {
 [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
 [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
 [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
 public struct RECT { public int L,T,R,B; }
}
"@
[void][PW]::SetProcessDPIAware()

Get-Process pythonw -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Process -FilePath "venv\Scripts\pythonw.exe" -ArgumentList "-m", "core"

$p = $null
for ($i = 0; $i -lt 40; $i++) {
    Start-Sleep -Milliseconds 500
    $p = Get-Process pythonw -ErrorAction SilentlyContinue |
        Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
    if ($p) { break }
}
if (-not $p) { throw "the app did not open a window" }
Start-Sleep -Seconds 3

$r = New-Object PW+RECT
[void][PW]::GetWindowRect($p.MainWindowHandle, [ref]$r)
$w = $r.R - $r.L
$h = $r.B - $r.T
$bmp = New-Object System.Drawing.Bitmap($w, $h)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$hdc = $g.GetHdc()
$ok = [PW]::PrintWindow($p.MainWindowHandle, $hdc, 2)   # 2 = PW_RENDERFULLCONTENT
$g.ReleaseHdc($hdc)
$g.Dispose()

$dir = Split-Path -Parent $Out
if ($dir -and -not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
$bmp.Save((Join-Path (Get-Location) $Out), [System.Drawing.Imaging.ImageFormat]::Png)
$bmp.Dispose()

Get-Process pythonw -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
"PrintWindow=$ok  saved $Out ($w x $h)"
