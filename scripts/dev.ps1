param(
    [ValidateRange(1, 65535)]
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $python = "python"
    if (Test-Path -LiteralPath ".venv/Scripts/python.exe") {
        $python = ".venv/Scripts/python.exe"
    }
    & $python -B -m uvicorn backend.app.main:create_app --factory --host 127.0.0.1 --port $Port --no-access-log --no-proxy-headers
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
