param(
    [string]$Python = "python",
    [ValidateRange(1, 65535)]
    [int]$Port = 8001
)

$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if ($Python -eq "python" -and (Test-Path -LiteralPath ".venv/Scripts/python.exe")) {
        $Python = ".venv/Scripts/python.exe"
    }
    & $Python -B -m uvicorn backend.app.mock:app --host 127.0.0.1 --port $Port --no-access-log --no-proxy-headers
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
