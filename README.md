# AUttar

AUttar is a conversational search prototype for AU Small Finance Bank's public website. It searches approved AU content and returns verified answers with source links in English, Hindi and Hinglish. Voice input is optional. Questions requiring account access, transactions or unsupported claims are refused.

## User flow

```mermaid
flowchart TD
    A[Type a question or hold to speak] --> B[Mask sensitive input]
    B --> C[Detect language and retrieve AU passages]
    C --> D[Draft and verify claims and citations]
    D -->|Supported| E[Display answer, sources and reviewed suggestions]
    D -->|Insufficient evidence| F[Explain that an answer could not be verified]
    E --> G[Full-page chat saves the completed conversation]
    F --> G
```

## Architecture

```mermaid
flowchart LR
    WEB[AU website sitemap] --> CRAWL[Python crawler and chunker]
    CRAWL --> DB[(SQLite crawl and chat data)]
    CRAWL --> SNAP[Versioned local snapshot]
    SNAP --> S3[(Private S3 snapshot archive)]
    SNAP --> PC[(Pinecone E5 index)]
    UI[TypeScript full-page app or widget] --> API[FastAPI / SSE]
    UI -->|Voice audio| API
    API --> STT[Sarvam speech-to-text]
    STT --> API
    API --> GUARD[Masking and verification]
    GUARD --> PC
    GUARD --> SNAP
    GUARD --> OPENAI[OpenAI answer and review]
    GUARD --> OLLAMA[Ollama local excerpt selection]
    GUARD --> DB
```

The full-page frontend and popup widget use the same chat panel. FastAPI sends status events first and reveals the result after verification. The OpenAI route searches Pinecone and resolves citations against a matching local published snapshot. The Ollama route uses a separate local snapshot and checked excerpts. SQLite stores crawl metadata and browser-owned chat sessions. Browser history expires after 90 days and is cleaned on subsequent history access.

## Technology

| Technology | Purpose |
| --- | --- |
| Python, FastAPI, Uvicorn, Pydantic | API, validation, ingestion and verified streaming |
| TypeScript, Vite, Web Components and Shadow DOM | Full-page chat, isolated embeddable widget and development servers |
| OpenAI Chat API | Optional multilingual routing, grounded answer drafting and review |
| Ollama, llama3.1:8b and bge-m3 | Local excerpt selection and local multilingual embeddings |
| Pinecone managed multilingual-e5-large | Search over the published banking corpus |
| SQLite | Local crawl records, publication metadata and chat sessions |
| Amazon S3 and AWS CLI | Optional snapshot archive and verification |
| Sarvam Saaras | Optional speech transcription |
| Beautiful Soup, PyMuPDF and PyYAML | Website extraction, PDF processing and crawl configuration |
| pytest, Vitest, JSON Schema and OpenAPI | Tests, frontend checks and API contracts |

The OpenAI embedding setting is reserved for a future integration. Existing Pinecone data uses multilingual-e5-large. The Ollama demo is extractive and covers the pages in its locally built snapshot. Numeric answers and multilingual results remain subject to verification and may be refused.

## Windows local setup

For the AWS demo, use the [deployment runbook](Docs/AWS_DEPLOYMENT.md) to
build a release archive, deploy on the team EC2 instance with HTTPS, and run
the concurrency smoke check. The [manual evaluation sheet](Docs/Test_docs/AUTTAR_MANUAL_EVAL_50.csv)
contains fifty customer questions and their intended behavior.

Install Python 3.11 or newer, Node.js 22.12 or newer and Git. In PowerShell, from the repository root:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements/dev.lock
npm.cmd --prefix widget ci
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Keep your existing .env if already configured. Fill secrets locally and never commit them. Process environment variables override file values. A fresh clone also needs its own approved crawl and local snapshots under data/, which Git does not contain.

### OpenAI and Pinecone

In .env set OPENAI_API_KEY, OPENAI_CHAT_MODEL, PINECONE_API_KEY and PINECONE_INDEX_HOST to your own values. Set AUTTAR_BASE_URL and AUTTAR_ALLOWED_HOSTS for the approved AU domains. The server requires data/auttar.db and the local published Pinecone E5 snapshot with a matching publication record. Copying only the snapshot JSON does not recreate that database record. Publish the approved banking corpus from the machine holding the crawl database using scripts/crawl.ps1 publish. AWS credentials and AUTTAR_S3_BUCKET are needed for S3 publishing, not for answering from an already published local snapshot.

```dotenv
AUTTAR_MODE=local
OPENAI_CHAT_MODEL=gpt-5.4-mini
SUGGESTION_QUESTIONS=True
SUGGESTION_QUESTIONS_COUNT=3
RAG_TOP_K=15
MAX_OUTPUT_TOKENS=2048
RAG_TOP_P=1.0
TEMPERATURE=0.2
AUTTAR_BASE_URL=https://www.au.bank.in
AUTTAR_ALLOWED_HOSTS=www.au.bank.in,www.aubank.in
AUTTAR_WIDGET_API_PORT=8010
```

The suggestion count accepts 0–10 and caps reviewed suggestions. The model may return fewer. SUGGESTION_QUESTIONS=False disables them.

Start the backend:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\dev.ps1 -OpenAI -Port 8010
```

### Ollama

Install and start Ollama. Pull the local models:

```powershell
ollama pull llama3.1:8b
ollama pull llama3.2:latest
ollama pull bge-m3:latest
```

Set the following in .env:

```dotenv
AUTTAR_MODE=local
AUTTAR_OLLAMA_URL=http://127.0.0.1:11434
AUTTAR_LLM_MODEL=llama3.1:8b
AUTTAR_LLM_FALLBACK_MODEL=llama3.2:latest
AUTTAR_EMBEDDING_MODEL=bge-m3:latest
AUTTAR_WIDGET_API_PORT=8010
```

First ingest an approved AU page into data/auttar.db. Then build the snapshot using a canonical URL present in that database:

```powershell
$env:AUTTAR_LOAD_LOCAL_ENV = '1'
.\.venv\Scripts\python.exe -B -m backend.app.domain.live_snapshot --ollama --url 'https://www.au.bank.in/personal-banking/savings-account/aarambh-savings-account'
Remove-Item Env:AUTTAR_LOAD_LOCAL_ENV
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\dev.ps1 -Ollama -Port 8010
```

### Open the interface

In a second PowerShell terminal at the repository root:

```powershell
npm.cmd --prefix frontend run dev
```

Open http://127.0.0.1:5174. For the popup demo use:

```powershell
npm.cmd --prefix widget run dev -- --mode local-api
```

Open http://127.0.0.1:5173. The API health endpoint is http://127.0.0.1:8010/v1/health. Stop a running server with Ctrl+C before restarting it on the same port.

Optional voice input needs SARVAM_API_KEY, AUTTAR_SPEECH_PROVIDER and AUTTAR_SARVAM_MODEL configured in .env. See Docs/VOICE_PLAN.md and .env.example.

## Verify

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check.ps1
npm.cmd --prefix widget test
npm.cmd --prefix frontend run build
```

Try the questions in Docs/Test_docs/AUTTAR_CRAWLED_DATA_QUESTIONS.txt and inspect each citation. The mock API can be started with scripts/mock.ps1 for fixture-only testing.
