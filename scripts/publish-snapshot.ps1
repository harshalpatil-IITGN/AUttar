$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $python = "python"
    if (Test-Path -LiteralPath ".venv/Scripts/python.exe") {
        $python = ".venv/Scripts/python.exe"
    }
    & $python -B -m scripts.publish_snapshot @args
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
 