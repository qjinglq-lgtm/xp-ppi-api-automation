param(
    [string]$Url = "http://venus.test.xiaopeng.local/ppi/carModel"
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot

Push-Location $projectRoot
try {
    python -m playwright codegen $Url
}
finally {
    Pop-Location
}
