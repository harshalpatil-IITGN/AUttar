param(
    [Parameter(Mandatory, Position=0)]
    [ValidateSet("discover", "run", "ingest-local", "report")]
    [string]$Command,
    [int]$Limit = 150,
    [string]$Scope = "/",
    [int]$RunId
)

$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $python = "python"
    if (Test-Path -LiteralPath ".venv/Scripts/python.exe") {
        $python = ".venv/Scripts/python.exe"
    }
    $cli = @($Command)
    if ($Command -eq "run") {
        $cli += @("--limit", $Limit, "--scope", $Scope)
    } elseif ($Command -eq "report" -and $PSBoundParameters.ContainsKey("RunId")) {
        $cli += @("--run-id", $RunId)
    }
    & $python -B -m backend.app.ingestion.cli @cli
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
