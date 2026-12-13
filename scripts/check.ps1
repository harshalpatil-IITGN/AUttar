param([string]$Python = "python")

$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if ($Python -eq "python" -and (Test-Path -LiteralPath ".venv/Scripts/python.exe")) {
        $Python = ".venv/Scripts/python.exe"
    }
    & $Python -B scripts/check_ignores.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $Python -B -m pytest backend/tests
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
