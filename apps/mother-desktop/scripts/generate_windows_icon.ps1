$ErrorActionPreference = "Stop"

$RepositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
$SourcePng = Join-Path $RepositoryRoot "docs\design\assets\glafira-logo.png"
$IconDirectory = Join-Path $PSScriptRoot "..\src-tauri\icons"
$IconPath = Join-Path $IconDirectory "icon.ico"

if (-not (Test-Path $SourcePng -PathType Leaf)) {
    throw "Official GLAFIRA logo asset is missing: $SourcePng"
}

Add-Type -AssemblyName System.Drawing
New-Item -ItemType Directory -Path $IconDirectory -Force | Out-Null

$SourceBitmap = $null
$TemporaryIconPath = Join-Path $IconDirectory ("icon.{0}.tmp" -f [Guid]::NewGuid().ToString("N"))

try {
    # Load only inside try so every successful acquisition is disposed in finally.
    $SourceBitmap = [System.Drawing.Bitmap]::FromFile($SourcePng)
    if ($SourceBitmap.Width -ne 64 -or $SourceBitmap.Height -ne 64) {
        throw "Official GLAFIRA logo must be 64x64 pixels; found $($SourceBitmap.Width)x$($SourceBitmap.Height)"
    }

    # Build a 32-bit DIB-backed ICO directly. GetHicon() is intentionally avoided:
    # it can discard per-pixel alpha and flatten antialiased transparent edges.
    $pixelBytes = [byte[]]::new(64 * 64 * 4)
    $offset = 0
    for ($y = 63; $y -ge 0; $y--) {
        for ($x = 0; $x -lt 64; $x++) {
            $pixel = $SourceBitmap.GetPixel($x, $y)
            $pixelBytes[$offset++] = $pixel.B
            $pixelBytes[$offset++] = $pixel.G
            $pixelBytes[$offset++] = $pixel.R
            $pixelBytes[$offset++] = $pixel.A
        }
    }

    # 64 rows x 8 bytes; zero means the 32-bit alpha channel controls transparency.
    $andMask = [byte[]]::new(64 * 8)
    $imageSize = 40 + $pixelBytes.Length + $andMask.Length
    $iconStream = [System.IO.File]::Open(
        $TemporaryIconPath,
        [System.IO.FileMode]::CreateNew,
        [System.IO.FileAccess]::Write,
        [System.IO.FileShare]::None
    )
    try {
        $writer = [System.IO.BinaryWriter]::new($iconStream)
        try {
            # ICONDIR
            $writer.Write([UInt16]0)
            $writer.Write([UInt16]1)
            $writer.Write([UInt16]1)
            # ICONDIRENTRY
            $writer.Write([byte]64)
            $writer.Write([byte]64)
            $writer.Write([byte]0)
            $writer.Write([byte]0)
            $writer.Write([UInt16]1)
            $writer.Write([UInt16]32)
            $writer.Write([UInt32]$imageSize)
            $writer.Write([UInt32]22)
            # BITMAPINFOHEADER (height includes XOR and AND masks)
            $writer.Write([UInt32]40)
            $writer.Write([Int32]64)
            $writer.Write([Int32]128)
            $writer.Write([UInt16]1)
            $writer.Write([UInt16]32)
            $writer.Write([UInt32]0)
            $writer.Write([UInt32]$pixelBytes.Length)
            $writer.Write([Int32]0)
            $writer.Write([Int32]0)
            $writer.Write([UInt32]0)
            $writer.Write([UInt32]0)
            $writer.Write($pixelBytes)
            $writer.Write($andMask)
            $writer.Flush()
        }
        finally {
            $writer.Dispose()
        }
    }
    finally {
        $iconStream.Dispose()
    }

    # Atomic same-directory replacement: an interrupted write never truncates icon.ico.
    if (Test-Path $IconPath -PathType Leaf) {
        [System.IO.File]::Replace($TemporaryIconPath, $IconPath, [NullString]::Value)
    }
    else {
        [System.IO.File]::Move($TemporaryIconPath, $IconPath)
    }
}
finally {
    if ($null -ne $SourceBitmap) {
        $SourceBitmap.Dispose()
    }
    if (Test-Path $TemporaryIconPath -PathType Leaf) {
        Remove-Item -LiteralPath $TemporaryIconPath -Force
    }
}

$iconBytes = [System.IO.File]::ReadAllBytes($IconPath)
if ($iconBytes.Length -ne (22 + 40 + (64 * 64 * 4) + (64 * 8))) {
    throw "Generated GLAFIRA Windows icon has an unexpected size: $IconPath"
}
if ($iconBytes[0] -ne 0 -or $iconBytes[1] -ne 0 -or $iconBytes[2] -ne 1 -or $iconBytes[4] -ne 1) {
    throw "Generated GLAFIRA Windows icon has an invalid ICO directory: $IconPath"
}
Write-Output "GLAFIRA_ICON=$IconPath"
