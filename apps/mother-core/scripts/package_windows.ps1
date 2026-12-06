$ErrorActionPreference = "Stop"

$CoreRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Python = Join-Path $CoreRoot ".venv\Scripts\python.exe"
$Source = Join-Path $CoreRoot "src"
$Dist = Join-Path $CoreRoot "dist"
$Work = Join-Path $CoreRoot "build\pyinstaller"
$Executable = Join-Path $Dist "GLAFIRA-Core-Lite\GLAFIRA-Core-Lite.exe"

if (-not (Test-Path $Python -PathType Leaf)) {
    throw "Locked Core Lite virtual environment is missing: $Python"
}
$Mutex = [System.Threading.Mutex]::new($false, "Local\GLAFIRA-Core-Lite-Package")
$HasMutex = $false
try {
    try {
        $HasMutex = $Mutex.WaitOne([TimeSpan]::FromMinutes(10))
    }
    catch [System.Threading.AbandonedMutexException] {
        $HasMutex = $true
    }
    if (-not $HasMutex) {
        throw "Timed out waiting for another Core Lite packaging invocation to finish"
    }

    if (Test-Path $Dist) { Remove-Item $Dist -Recurse -Force }
    if (Test-Path $Work) { Remove-Item $Work -Recurse -Force }
    New-Item -ItemType Directory -Path $Work -Force | Out-Null
    
    $PyInstallerArgs = @(
        "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--console",
        "--name", "GLAFIRA-Core-Lite",
        "--distpath", $Dist,
        "--workpath", $Work,
        "--specpath", $Work,
        "--paths", $Source,
        "--collect-all", "fastapi",
        "--collect-all", "starlette",
        "--collect-all", "uvicorn",
        "--collect-all", "pydantic",
        "--collect-all", "pydantic_core",
        "--collect-all", "anyio",
        "--collect-all", "argon2",
        "--collect-all", "cryptography",
        "--collect-all", "cffi",
        (Join-Path $PSScriptRoot "frozen_entry.py")
    )
    
    Push-Location $CoreRoot
    try {
        & $Python @PyInstallerArgs
        if ($LASTEXITCODE -ne 0) {
            throw "PyInstaller failed with exit code $LASTEXITCODE"
        }
    }
    finally {
        Pop-Location
    }
    
    if (-not (Test-Path $Executable -PathType Leaf)) {
        throw "Frozen Core Lite executable was not produced: $Executable"
    }
    & $Python (Join-Path $PSScriptRoot "smoke_test_frozen_core.py")
    if ($LASTEXITCODE -ne 0) {
        throw "Frozen Core Lite smoke test failed with exit code $LASTEXITCODE"
    }
    
}
finally {
    if ($HasMutex) {
        $Mutex.ReleaseMutex()
    }
    $Mutex.Dispose()
}
Write-Output "CORE_LITE_EXE=$Executable"
