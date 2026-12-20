param(
    [Parameter(Mandatory, Position=0)]
    [ValidateSet("discover", "plan", "run", "pipeline", "publish", "ingest-local", "report")]
    [string]$Command,
    [int]$Limit,
    [switch]$AllBanking,
    [switch]$Ocr,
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
    if ($Command -in @("plan", "run", "pipeline")) {
        $cli += @("--scope", $Scope)
        if ($PSBoundParameters.ContainsKey("Limit")) {
            $cli += @("--limit", $Limit)
        }
    } elseif ($Command -eq "report" -and $PSBoundParameters.ContainsKey("RunId")) {
        $cli += @("--run-id", $RunId)
    }
    if ($AllBanking -and $Command -in @("discover", "plan", "run")) {
        $cli += "--all-banking"
    }
    if ($Ocr -and $Command -in @("run", "pipeline")) { $cli += "--ocr" }
    & $python -B -m backend.app.ingestion.cli @cli
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
