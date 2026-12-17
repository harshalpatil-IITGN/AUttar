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

### Publish and search the Pinecone E5 snapshot

Create a Pinecone document index named `auttar-multilingual-e5-large-1024d`.
Add a string field named `chunk_text` with **Dense embedding** set to
`multilingual-e5-large`. Fill in the bare index host and API key in `.env`.
Set `AUTTAR_S3_BUCKET` to the private, versioned bucket in Mumbai and
`AUTTAR_AWS_PROFILE` to your authenticated AWS CLI v2 profile.

Run these commands from the repository root in PowerShell.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\publish-snapshot.ps1 build
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\publish-snapshot.ps1 check
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\publish-snapshot.ps1 pinecone
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\publish-snapshot.ps1 search
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\publish-snapshot.ps1 s3
```

The build copies the reviewed public AU passages from the local Ollama snapshot
into `data/gate3/pinecone_e5_snapshot.json`. Pinecone embeds the passages at upload
and the questions at search time. Search prints source URLs and scores for a
question entered at the prompt. The S3 command archives the passage snapshot
under `snapshots/<snapshot-id>/` and verifies the downloaded file by SHA-256.
Multilingual widget answers are pending.
See the [Pinecone model guide](https://docs.pinecone.io/models/multilingual-e5-large).

### Crawl public banking pages and publish the corpus

Set the identifying crawl contact in PowerShell before running discovery or the
live crawl. Use the AWS CLI profile and Pinecone settings from the preceding section.

```powershell
$env:AUTTAR_CRAWL_CONTACT = 'your-approved-contact@example.com'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\publish-snapshot.ps1 check-s3
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\crawl.ps1 pipeline
```

The pipeline refreshes the sitemap, crawls the public banking scope in
`config/crawl_scope.yaml`, and publishes the SQLite corpus. It follows eligible links
from HTML pages, including eligible PDFs. It honours robots.txt, sends at most one
request per second, and stops before publication if the site blocks the crawl.
JavaScript rendering and OCR are outside this crawler.

For separate stages, run the following in order. Discovery writes the sitemap
inventory. The plan reads that file locally. The run fetches pages and writes
canonical records, links, chunks, and crawl outcomes to `data/auttar.db`.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\crawl.ps1 discover -AllBanking
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\crawl.ps1 plan -AllBanking
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\crawl.ps1 run -AllBanking
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\crawl.ps1 publish
```

`publish` works from the existing SQLite database without crawling again. It
archives one object per snapshot ID to S3 and downloads it to verify the hash.
It then syncs one Pinecone namespace named `banking`. Stable chunk IDs allow
updates in place, and SQLite tracks sent content hashes so unchanged passages
skip embedding. The publisher removes retired IDs and records the verified
Pinecone count and S3 location in the publishing workflow. Run one publisher
at a time for the banking namespace. Use `crawl.ps1 report` to inspect crawl outcomes.


## Optional Sarvam voice input

Local `.env`: set `SARVAM_API_KEY` privately, `AUTTAR_SPEECH_PROVIDER=sarvam`,
`AUTTAR_SARVAM_MODEL=saaras:v4` and `AUTTAR_VOICE_MAX_SECONDS=30`.
Restart the API after changes. The maximum accepts integers 1-30 because Sarvam
REST accepts at most 30 seconds; increasing beyond 30 requires another transport.
Keys remain on the backend. No AWS resources are required for speech.

Start the API with `powershell.exe -NoProfile -ExecutionPolicy Bypass -File
.\scripts\dev.ps1 -Ollama -Port 8010`. In a second terminal run
`$env:AUTTAR_WIDGET_API_PORT='8010'`, then `cd widget` and
`npm.cmd run dev -- --mode local-api`. Open http://localhost:5173/widget.
Allow microphone permission. Hold **Hold to speak** (pointer, Space or Enter),
speak, then release. Review/edit the masked transcript before pressing Ask.
Closing the panel cancels capture and releases microphone tracks. Use localhost
or HTTPS for microphone access. Browser audio capture uses Web Audio; test target
browsers before deployment. The mock returns labelled synthetic text without
contacting Sarvam. The app processes audio in memory; provider retention is
separate and must be reviewed before use with real users.

Verify http://127.0.0.1:8010/v1/speech/config reports enabled=true and
max_seconds=30; this does not verify the API key or available credits. A real
spoken test is needed for that. Speech recognition does not enable the pending
Hindi/Hinglish answer generation work automatically.


## Full-page chat and popup

Set `AUTTAR_WIDGET_API_PORT=8010` in the root local `.env` (already added).
Restart Vite after changing the value. Only this public port is read by Vite;
API keys stay on the backend. Start the backend with
`powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\dev.ps1 -Ollama -Port 8010`.

Popup: `cd widget` then `npm.cmd run dev -- --mode local-api` (port 5173).
Full page: `cd frontend` then `npm.cmd run dev -- --mode local-api` (port 5174).
Both commands start from the repository root. The frontend reuses the widget's
installed build tools; on a fresh checkout run `npm.cmd ci` inside widget first.
The former frontend/app.py remains legacy and is not the new entry point.

Voice: hold to speak, wait for Recording, speak, then release. On the first
permission prompt, grant access and hold again. Review the resulting transcript
before Ask. No speech is sent when capture is cancelled or silence is detected.
No previous sessions are stored or displayed; New chat clears the current view.


## Pinecone-backed verified chat

Start from the repository root:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\dev.ps1 -Pinecone -Port 8010
```

This opt-in mode uses the published E5 banking snapshot and its matching SQLite
publication record. Keep data/gate3/pinecone_e5_snapshot.json and data/auttar.db
on this machine. It uses Pinecone's hosted multilingual-e5-large query embedding;
Ollama and AWS authentication are not needed for this mode. Credentials are loaded
privately by the existing provider configuration. Restart after publishing a new
snapshot. Existing local/Ollama modes remain available without Pinecone or AWS.

In another terminal, `cd frontend` and `npm.cmd run dev -- --mode local-api`;
open http://127.0.0.1:5174/. Or `cd widget` and run the same npm command for
http://127.0.0.1:5173/. AUTTAR_WIDGET_API_PORT in local configuration is 8010.
Stop the previous API on that port before starting the Pinecone launcher.

Choose English. Ask "Tell me about debit card" or "What is a debit card?".
Expect an excerpt with an AU source link. Open the link and compare the sentence.
Ask an unrelated topic or a synthetic PIN: expect no supported answer and no
sensitive digits echoed. Inspect /v1/chat in browser Network: checking_sources
must precede verified and answer; provider failures end with answer_unavailable
and no answer event. A sensitive question must not reach Pinecone. The quoted
answer text comes from the validated local snapshot, never remote instructions.

English information requests are currently bounded to What is/are, Tell me about,
Give me information about and the existing account inclusion forms. Numeric,
rate/fee, eligibility, advice, transaction and non-English requests still refuse.
This is verified excerpt retrieval, not unrestricted generative conversation.


## OpenAI answers over the published Pinecone corpus

The opt-in OpenAI backend finds evidence in the existing `banking` namespace,
then writes and reviews cited answers in English, Hindi or Hinglish. Sarvam
still transcribes microphone input. The full page and popup detect the language
from the typed question or transcript without a language picker.

Add these settings to your existing root `.env`. Use the full OpenAI API secret
from the project in the organization with the organizer credits. Keep your
existing Pinecone and optional Sarvam credentials. The environment template
contains the setting names and valid ranges.

```dotenv
OPENAI_API_KEY=<your project API key>
OPENAI_CHAT_MODEL=gpt-5.4-mini
SUGGESTION_QUESTIONS=True
RAG_TOP_K=15
MAX_OUTPUT_TOKENS=2048
RAG_TOP_P=1.0
TEMPERATURE=0.2
```

Lower temperature reduces variation. A lower top-p restricts the pool of likely
next tokens. Start by tuning temperature with top-p left at 1.0. Routing and
review use fixed sampling settings. API access and credit balances are managed
in the OpenAI Platform organization that owns the key.

From the repository root, stop the old API on port 8010 and start this mode:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\dev.ps1 -OpenAI -Port 8010
```

In a second terminal run `cd frontend` and `npm.cmd run dev -- --mode local-api`.
Open http://127.0.0.1:5174/. For the popup, run the same npm command in `widget`
and open http://127.0.0.1:5173/. The Vite proxy uses port 8010 in local API mode.

Try "How do I open a kids savings account at AU Bank?", "What loan options are
available at AU Bank?", and "Debit card kya hota hai?". For the opening question,
check that any application instructions cite the Kids Savings Account page and
that its How to apply section supports those instructions. When suggestions are
enabled, related questions require evidence in the cited passages. Also test an
unrelated question and confirm it receives a refusal.

The mode requires the published local passage snapshot and SQLite publication
record. Switching the answer model requires no crawl, embedding rebuild, S3
login or republish. A future switch to OpenAI embeddings would require embedding
all saved chunks again and switching the query embedder and index together.

The app masks sensitive input, checks each evidence quote and resolves citations
from the local snapshot. A separate model call checks whether the cited evidence
supports the wording and answers the question. That semantic review is fallible
and its coverage has not been benchmarked. The mode still blocks numeric claims
until reviewed numeric facts are connected to the verifier. Several model calls
may be needed for a single answer. Live use consumes API and Pinecone usage.
