$ErrorActionPreference = "Stop"

$RepositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
$SourcePng = Join-Path $RepositoryRoot "docs\design\assets\glafira-logo.png"
$IconDirectory = Join-Path $PSScriptRoot "..\src-tauri\icons"
$IconPath = Join-Path $IconDirectory "icon.ico"

if (-not (Test-Path $SourcePng -PathType Leaf)) {
    throw "Official GLAFIRA logo asset is missing: $SourcePng"
}

Add-Type -AssemblyName System.Drawing
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class GlafiraNativeMethods {
    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool DestroyIcon(IntPtr handle);
}
"@
New-Item -ItemType Directory -Path $IconDirectory -Force | Out-Null

$SourceBitmap = [System.Drawing.Bitmap]::FromFile($SourcePng)
$Bitmap = New-Object System.Drawing.Bitmap(256, 256)
$Graphics = [System.Drawing.Graphics]::FromImage($Bitmap)
$Graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
$Graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$Graphics.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
$Handle = [IntPtr]::Zero

try {
    $Graphics.Clear([System.Drawing.Color]::Transparent)
    $Graphics.DrawImage($SourceBitmap, 0, 0, 256, 256)
    $Handle = $Bitmap.GetHicon()
    $Icon = [System.Drawing.Icon]::FromHandle($Handle)
    $Stream = [System.IO.File]::Create($IconPath)
    try { $Icon.Save($Stream) } finally { $Stream.Dispose() }
}
finally {
    if ($Handle -ne [IntPtr]::Zero) { [void][GlafiraNativeMethods]::DestroyIcon($Handle) }
    $Graphics.Dispose()
    $Bitmap.Dispose()
    $SourceBitmap.Dispose()
}

if (-not (Test-Path $IconPath -PathType Leaf)) {
    throw "GLAFIRA Windows icon was not generated: $IconPath"
}
Write-Output "GLAFIRA_ICON=$IconPath"
