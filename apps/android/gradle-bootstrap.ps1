param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $GradleArguments
)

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
$ExpectedSha256 = $Properties["distributionSha256Sum"]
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

if (-not (Test-Path -LiteralPath $GradleExecutable -PathType Leaf)) {
    New-Item -ItemType Directory -Path $DistributionDir -Force | Out-Null
    if (Test-Path -LiteralPath $GradleHome) {
        Remove-Item -LiteralPath $GradleHome -Recurse -Force
    }

    $Archive = Join-Path $DistributionDir "gradle-$Version-bin.zip"
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri $DistributionUrl -OutFile $Archive -UseBasicParsing

    $ActualSha256 = (Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($ActualSha256 -ne $ExpectedSha256) {
        Remove-Item -LiteralPath $Archive -Force -ErrorAction SilentlyContinue
        throw "Gradle distribution checksum mismatch: expected $ExpectedSha256, got $ActualSha256"
    }

    Expand-Archive -LiteralPath $Archive -DestinationPath $DistributionDir -Force
    Remove-Item -LiteralPath $Archive -Force
    if (-not (Test-Path -LiteralPath $GradleExecutable -PathType Leaf)) {
        throw "Gradle archive did not contain the expected executable: $GradleExecutable"
    }
}

& $GradleExecutable @GradleArguments
exit $LASTEXITCODE
