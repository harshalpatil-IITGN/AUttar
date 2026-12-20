param(
    [ValidateRange(1, 65535)]
    [int]$Port = 8000,
    [switch]$Ollama,
    [switch]$Pinecone,
    [switch]$OpenAI
)

$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
$previousLoadFlag = $env:AUTTAR_LOAD_LOCAL_ENV
$previousRetrievalProvider = $env:AUTTAR_RETRIEVAL_PROVIDER
$previousAnswerProvider = $env:AUTTAR_ANSWER_PROVIDER
$previousEnvironment = $env:AUTTAR_ENVIRONMENT
try {
    $env:AUTTAR_ENVIRONMENT = 'development'
    if ($OpenAI -and $Ollama) { throw 'Choose either -OpenAI or -Ollama.' }
    if ($OpenAI) { $env:AUTTAR_ANSWER_PROVIDER = 'openai' }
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
    $env:AUTTAR_ANSWER_PROVIDER = $previousAnswerProvider
    $env:AUTTAR_ENVIRONMENT = $previousEnvironment
    Pop-Location
}
