# AUttar Codex kit

Copy everything in this folder into the root of the project repo (keep paths). Then:
1. Put the real GitHub usernames in `.github/CODEOWNERS`.
2. In the repo root: `codex --profile plan`, check `/model` and `/status`, then paste `INITIAL_PROMPT.md`.
3. Review `Docs/AUDIT.md`, `Docs/ROADMAP.md`, `Docs/PHASE1_PLAN.md`, then switch to `codex --profile build` for scaffolding.

AU bank website - https://www.au.bank.in/


## Run the local Ollama demo on Windows

Use `ollama list` to check the installed models. On a fresh machine, install the missing models:

```powershell
ollama pull llama3.1:8b
ollama pull llama3.2:latest
ollama pull bge-m3:latest
```

Add these local model settings to your ignored `.env` file.

```dotenv
AUTTAR_MODE=local
AUTTAR_OLLAMA_URL=http://127.0.0.1:11434
AUTTAR_LLM_MODEL=llama3.1:8b
AUTTAR_LLM_FALLBACK_MODEL=llama3.2:latest
AUTTAR_EMBEDDING_MODEL=bge-m3:latest
```

Use an approved canonical URL already present in `data/auttar.db` to build a separate Ollama snapshot. From the project root, opt into the local configuration. Explicit PowerShell environment variables override file values.

```powershell
$env:AUTTAR_LOAD_LOCAL_ENV = '1'
.\.venv\Scripts\python.exe -B -m backend.app.domain.live_snapshot --ollama --url 'https://www.au.bank.in/personal-banking/savings-account/aarambh-savings-account'
Remove-Item Env:AUTTAR_LOAD_LOCAL_ENV
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\dev.ps1 -Ollama
```

The snapshot stays under `data/`. A fresh clone needs its own approved local crawl or snapshot before serving citations. Rebuild the Ollama snapshot if the embedding model changes.

From a second terminal at the project root:

```powershell
Set-Location .\widget
npm.cmd ci
npm.cmd run dev -- --mode local-api
```

Open <http://127.0.0.1:5173> and try **What does AU say about RuPay Classic Debit Card?** If port 8000 is in use, stop the older API or start the Ollama API with `-Port 8010` and set `$env:AUTTAR_WIDGET_API_PORT = '8010'` before starting Vite. For the fixture demo, start `scripts/mock.ps1` and use `npm.cmd run dev` from `widget/`.

The Ollama demo supports English topic questions about one indexed AU page. The model selects from checked excerpts and the API returns the matching citations. Numeric answers remain pending the reviewed fact feed.

## Ask a local source question

With the Ollama API and widget running, try any of these English question forms against the indexed AU page:

- What does AU say about RuPay Classic Debit Card?
- Which RuPay Classic Debit Card comes with this account?
- Tell me about RuPay Classic Debit Card.
- Give me information about RuPay Classic Debit Card.

The response is an exact verified excerpt with its source. Questions about missing topics, rates, fees, personalized recommendations or account actions return a refusal. The current snapshot covers one page and does not provide conversational follow-up context.

## Select multiple source pages

Repeat the snapshot builder's --url argument for each approved canonical page already in the local SQLite crawl.
The builder accepts up to ten pages. A missing page or incompatible chunk fails the build before the
active snapshot file is replaced. Existing one-page snapshots still load.

```powershell
$env:AUTTAR_LOAD_LOCAL_ENV = '1'
.\.venv\Scripts\python.exe -B -m backend.app.domain.live_snapshot --ollama --url 'https://www.au.bank.in/personal-banking/savings-account/aarambh-savings-account' --url 'https://www.au.bank.in/personal-banking/savings-account/kids-savings-account'
Remove-Item Env:AUTTAR_LOAD_LOCAL_ENV
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\dev.ps1 -Ollama -Port 8010
```

For a matching topic, the API can show one checked excerpt per source page with its own citation. When
more than three indexed pages match, it shows a neutral cited page list. Page-list selection and
conversation context are pending. Review the selected pages for relevance before expanding the snapshot.
