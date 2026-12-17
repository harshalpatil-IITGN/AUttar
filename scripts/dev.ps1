param(
    [ValidateRange(1, 65535)]
    [int]$Port = 8000,
    [switch]$Ollama,
    [switch]$Pinecone
)

$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
$previousLoadFlag = $env:AUTTAR_LOAD_LOCAL_ENV
$previousRetrievalProvider = $env:AUTTAR_RETRIEVAL_PROVIDER
try {
    if ($Pinecone) { $env:AUTTAR_RETRIEVAL_PROVIDER = 'pinecone' }
    if ($Ollama) {
        $env:AUTTAR_LOAD_LOCAL_ENV = '1'
    }
    $python = "python"
    if (Test-Path -LiteralPath ".venv/Scripts/python.exe") {
        $python = ".venv/Scripts/python.exe"
    }
    & $python -B -m uvicorn backend.app.main:create_app --factory --host 127.0.0.1 --port $Port --no-access-log --no-proxy-headers
    exit $LASTEXITCODE
} finally {
    $env:AUTTAR_LOAD_LOCAL_ENV = $previousLoadFlag
    $env:AUTTAR_RETRIEVAL_PROVIDER = $previousRetrievalProvider
    Pop-Location
}
