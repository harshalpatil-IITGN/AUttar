param([string]$Python = "python")

$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if ($Python -eq "python" -and (Test-Path -LiteralPath ".venv/Scripts/python.exe")) {
        $Python = ".venv/Scripts/python.exe"
    }
    & $Python -B scripts/check_ignores.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    # Use a unique project-local path so an inaccessible Windows TEMP directory
    # or another concurrent check cannot block pytest's temporary fixtures.
    $pytestRoot = Join-Path (Get-Location) "data/pytest"
    New-Item -ItemType Directory -Path $pytestRoot -Force | Out-Null
    $pytestTemp = Join-Path $pytestRoot ([guid]::NewGuid().ToString("N"))
    & $Python -B -m pytest backend/tests --basetemp $pytestTemp
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
