$ErrorActionPreference = "Stop"

Add-Type -AssemblyName System.Drawing
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class GlafiraNativeMethods
{
    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool DestroyIcon(IntPtr handle);
}
"@

$Size = 256
$IconDirectory = Join-Path $PSScriptRoot "..\src-tauri\icons"
$IconPath = Join-Path $IconDirectory "icon.ico"
New-Item -ItemType Directory -Path $IconDirectory -Force | Out-Null

$Bitmap = New-Object System.Drawing.Bitmap($Size, $Size)
$Graphics = [System.Drawing.Graphics]::FromImage($Bitmap)
$Graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$Graphics.CompositingQuality = [System.Drawing.Drawing2D.CompositingQuality]::HighQuality
$Graphics.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
$Graphics.Clear([System.Drawing.Color]::Transparent)

for ($Index = 0; $Index -lt 5; $Index++) {
    $Graphics.ResetTransform()
    $Graphics.TranslateTransform($Size / 2, $Size / 2)
    $Graphics.RotateTransform($Index * 72)

    $Petal = New-Object System.Drawing.RectangleF(-31, -116, 62, 94)
    $PetalBrush = New-Object System.Drawing.Drawing2D.LinearGradientBrush(
        $Petal,
        [System.Drawing.Color]::FromArgb(255, 75, 220, 145),
        [System.Drawing.Color]::FromArgb(255, 18, 132, 78),
        [System.Drawing.Drawing2D.LinearGradientMode]::Vertical
    )
    $Graphics.FillEllipse($PetalBrush, $Petal)
    $PetalBrush.Dispose()

    $Gloss = New-Object System.Drawing.SolidBrush(
        [System.Drawing.Color]::FromArgb(105, 255, 255, 255)
    )
    $Graphics.FillEllipse($Gloss, -22, -108, 44, 25)
    $Gloss.Dispose()

    $Edge = New-Object System.Drawing.Pen(
        [System.Drawing.Color]::FromArgb(90, 0, 100, 55),
        2
    )
    $Graphics.DrawEllipse($Edge, $Petal)
    $Edge.Dispose()
}

$Graphics.ResetTransform()
$CenterBrush = New-Object System.Drawing.Drawing2D.LinearGradientBrush(
    (New-Object System.Drawing.Rectangle(105, 105, 46, 46)),
    [System.Drawing.Color]::FromArgb(255, 255, 255, 255),
    [System.Drawing.Color]::FromArgb(255, 225, 248, 233),
    [System.Drawing.Drawing2D.LinearGradientMode]::Vertical
)
$Graphics.FillEllipse($CenterBrush, 105, 105, 46, 46)
$CenterBrush.Dispose()

$CenterEdge = New-Object System.Drawing.Pen(
    [System.Drawing.Color]::FromArgb(90, 0, 115, 65),
    2
)
$Graphics.DrawEllipse($CenterEdge, 105, 105, 46, 46)
$CenterEdge.Dispose()

$Handle = [IntPtr]::Zero
try {
    $Handle = $Bitmap.GetHicon()
    $Icon = [System.Drawing.Icon]::FromHandle($Handle)
    $Stream = [System.IO.File]::Create($IconPath)
    try {
        $Icon.Save($Stream)
    }
    finally {
        $Stream.Dispose()
    }
}
finally {
    if ($Handle -ne [IntPtr]::Zero) {
        [void][GlafiraNativeMethods]::DestroyIcon($Handle)
    }
    $Graphics.Dispose()
    $Bitmap.Dispose()
}

if (-not (Test-Path $IconPath -PathType Leaf)) {
    throw "GLAFIRA Windows icon was not generated: $IconPath"
}
Write-Output "GLAFIRA_ICON=$IconPath"
