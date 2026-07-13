param(
    [string]$Env = "test",
    [string]$Markers = "",
    [string]$Keyword = ""
)

$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$reportDir = Join-Path $projectRoot "reports\$timestamp"

New-Item -ItemType Directory -Force -Path $reportDir | Out-Null

$htmlReport = Join-Path $reportDir "report.html"
$junitReport = Join-Path $reportDir "report.xml"

$pytestArgs = @(
    "--env=$Env",
    "--html=$htmlReport",
    "--self-contained-html",
    "--junitxml=$junitReport"
)

if ($Markers) {
    $pytestArgs += "-m"
    $pytestArgs += $Markers
}

if ($Keyword) {
    $pytestArgs += "-k"
    $pytestArgs += $Keyword
}

Push-Location $projectRoot
try {
    python -m pytest @pytestArgs
}
finally {
    Pop-Location
}

Write-Host "HTML report: $htmlReport"
Write-Host "JUnit report: $junitReport"
