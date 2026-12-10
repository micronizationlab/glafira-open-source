$ErrorActionPreference = "Stop"
$PropertiesPath = Join-Path $PSScriptRoot "gradle\wrapper\gradle-wrapper.properties"
if (-not (Test-Path -LiteralPath $PropertiesPath -PathType Leaf)) {
    throw "Gradle properties file is missing: $PropertiesPath"
}

$Properties = @{}
foreach ($Line in Get-Content -LiteralPath $PropertiesPath) {
    if ($Line -match "^\s*([^#!\s][^=]*)=(.*)$") {
        $Key = $Matches[1].Trim()
        $Value = $Matches[2].Trim().Replace("\:", ":")
        $Properties[$Key] = $Value
    }
}

$DistributionUrl = $Properties["distributionUrl"]
$ExpectedSha256 = ([string]$Properties["distributionSha256Sum"]).ToLowerInvariant()
if ($DistributionUrl -notmatch "^https://services\.gradle\.org/distributions/gradle-([0-9][0-9.]*)-bin\.zip$") {
    throw "Refusing untrusted Gradle distribution URL: $DistributionUrl"
}
$Version = $Matches[1]
if ($ExpectedSha256 -notmatch "^[0-9a-f]{64}$") {
    throw "Invalid Gradle distribution SHA-256 in $PropertiesPath"
}

if ($env:GRADLE_USER_HOME) {
    $GradleUserHome = $env:GRADLE_USER_HOME
} else {
    $GradleUserHome = Join-Path $env:USERPROFILE ".gradle"
}
$DistributionDir = Join-Path $GradleUserHome "wrapper\dists\glafira-gradle-$Version"
$GradleHome = Join-Path $DistributionDir "gradle-$Version"
$GradleExecutable = Join-Path $GradleHome "bin\gradle.bat"
$Mutex = [System.Threading.Mutex]::new($false, "Local\GLAFIRA-Gradle-bootstrap-$Version")
$MutexHeld = $false

try {
    try {
        $MutexHeld = $Mutex.WaitOne([TimeSpan]::FromMinutes(5))
    }
    catch [System.Threading.AbandonedMutexException] {
        # The previous bootstrap was interrupted. An abandoned mutex is now owned.
        $MutexHeld = $true
    }
    if (-not $MutexHeld) {
        throw "Timed out waiting for the Gradle bootstrap mutex"
    }

    # Recheck after acquiring the per-version lock. Never delete a distribution
    # that another process has just installed.
    if (-not (Test-Path -LiteralPath $GradleExecutable -PathType Leaf)) {
        New-Item -ItemType Directory -Path $DistributionDir -Force | Out-Null
        if (Test-Path -LiteralPath $GradleHome) {
            Remove-Item -LiteralPath $GradleHome -Recurse -Force
        }
        $StagingDir = Join-Path $DistributionDir (".bootstrap-" + [Guid]::NewGuid().ToString("N"))
        New-Item -ItemType Directory -Path $StagingDir -Force | Out-Null
        $Archive = Join-Path $StagingDir "gradle-$Version-bin.zip"

        try {
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            Invoke-WebRequest -Uri $DistributionUrl -OutFile $Archive -UseBasicParsing

            $ActualSha256 = (Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash.ToLowerInvariant()
            if ($ActualSha256 -ne $ExpectedSha256) {
                throw "Gradle distribution checksum mismatch: expected $ExpectedSha256, got $ActualSha256"
            }

            Expand-Archive -LiteralPath $Archive -DestinationPath $StagingDir -Force
            $StagedGradleHome = Join-Path $StagingDir "gradle-$Version"
            $StagedExecutable = Join-Path $StagedGradleHome "bin\gradle.bat"
            if (-not (Test-Path -LiteralPath $StagedExecutable -PathType Leaf)) {
                throw "Gradle archive did not contain the expected executable: $StagedExecutable"
            }

            Move-Item -LiteralPath $StagedGradleHome -Destination $GradleHome
            if (-not (Test-Path -LiteralPath $GradleExecutable -PathType Leaf)) {
                throw "Gradle distribution was not installed correctly: $GradleExecutable"
            }
        }
        finally {
            if (Test-Path -LiteralPath $StagingDir) {
                Remove-Item -LiteralPath $StagingDir -Recurse -Force -ErrorAction SilentlyContinue
            }
        }
    }
}
finally {
    if ($MutexHeld) {
        $Mutex.ReleaseMutex()
    }
    $Mutex.Dispose()
}


& $GradleExecutable @args
exit $LASTEXITCODE
