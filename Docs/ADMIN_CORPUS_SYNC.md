# Admin portal, corpus refresh and answer verification

Integration branch: `harshal/core-admin-corpus-sync`. This integrates Rishabh's
`rishabh/interface-mock-chat` branch (commit 5353d19) and extends its protected
dashboard. Test locally before deploying.

## 1. Start the chat and admin locally

Stop both previously running development terminals with Ctrl+C so the backend
imports the new code. At the repository root, verify that the integration branch
is checked out and that the admin directory exists.

```powershell
Set-Location 'E:\Hackathons\AU-Saarthi'
git branch --show-current
npm.cmd --prefix widget ci
```

Create an admin account once. The CLI reads the password using a hidden prompt.
Use a separate account for a second independent reviewer. If the username
already exists, use `reset-password <username>` instead of `create-user`.

```powershell
.\.venv\Scripts\python.exe -B -m backend.app.admin.cli create-user admin
.\.venv\Scripts\python.exe -B -m backend.app.admin.cli create-user reviewer
```

Terminal 1:

```powershell
$env:AUTTAR_ENVIRONMENT = 'development'
.\scripts\dev.ps1 -OpenAI -Port 8010
```

Terminal 2:

```powershell
npm.cmd --prefix frontend run dev
```

Open `http://127.0.0.1:5174/` for chat and `http://127.0.0.1:5174/admin/`
for the protected admin. Use the same hostname throughout so cookies work.
Sign into the admin using the account you created. The frontend development
server mounts the admin on the same origin. No additional admin Vite process
is required.

## 2. Observe current and future questions

- Overview and Conversation Analytics include the count of retained SQLite
  conversations, including chats saved before telemetry was introduced. Live
  operational panels count new requests and measured timings/outcomes. They may
  overlap the saved history, so do not sum both counts.
- Saved Chat Review reads safe, masked retained questions and the exact saved
  answer, rather than issuing the question again. It shows the citation links and
  permits two independent 0–2 correctness/completeness ratings and counts of
  correct citations and unsupported claims. Scores are linked to the interaction
  and removed with it. No historical latency, retrieval ranks or correctness
  scores are fabricated. The local development origin is the only place where
  individual saved-chat review is enabled; elsewhere the dashboard shows
  aggregate retained counts and existing ratings. Sensitive questions are omitted
  from this review. Regular telemetry does not store live question text.
- Benchmark Evaluation uses the existing development dataset and separate
  evaluation store. Start a run, then review its results with the two admin
  accounts. This invokes the configured answer provider and uses its quota. The
  results are not automatically a score for real customer conversations.

## 3. Crawl & Ingest Pipeline

The sidebar opens the persistent job page. One server-owned background job can
run at a time. Navigating to another sidebar section or closing the tab does
not interrupt it. The server must remain running. A server restart marks an
unfinished job interrupted; start another job to resume. A separate corpus lock
prevents concurrent CLI/admin mutations. The dashboard displays the current
stage, processed/queued URLs, estimated stage time, OCR statistics, vector upsert
and deletion batches, failures and verified publication ID.

### Set up OCR

The local English recognition model was downloaded to ignored `data/ocr/`
during implementation. It uses the existing PyMuPDF/Tesseract engine and
requires no OCR API key. If it is missing, download the pinned official model:

```powershell
New-Item -ItemType Directory -Force -Path .\data\ocr | Out-Null
Invoke-WebRequest -Uri 'https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/eng.traineddata' -OutFile .\data\ocr\eng.traineddata
```

Optional `AUTTAR_OCR_LANGUAGES=eng+hin` requires the corresponding traineddata
files; `AUTTAR_OCR_TESSDATA` can point to an approved local model directory.
If the Tesseract CLI is installed, `AUTTAR_TESSERACT_CMD` can specify its path.
The OCR option indicates whether its dependencies are available. For EC2,
install the approved OCR model on the server in `/opt/auttar/data/ocr/` or
install the Linux Tesseract package and language data. It is intentionally not
included in the public deployment archive.

### Run a limited test first

1. Choose **Discover and crawl only**.
2. Set the URL limit to 10–20 for a quick test, enable OCR, and confirm the
   approved scope. Start the pipeline.
3. Switch to a different sidebar option, then return. Confirm progress is still
   present. Close and reopen the browser tab and reload the same admin page.
4. Inspect the result, including blocked/failed/short pages and OCR counters.
   An ETA is for the current stage, and can change as more links are discovered.
5. Run a full crawl after testing by removing the URL limit. The latest live
   inventory contains 3,214 URLs; the expanded public banking scope selects
   2,502 of these before link discovery. At one request per second, a full run
   takes at least approximately 42 minutes, plus discovered documents, retries,
   extraction, OCR and publication time. A bounded crawl cannot publish directly.

The CLI equivalent, for separate crawl-only testing (avoid running it while the
admin job is active):

```powershell
.\scripts\crawl.ps1 discover -AllBanking
.\scripts\crawl.ps1 run -AllBanking -Ocr -Limit 20
.\scripts\crawl.ps1 report
```

The crawler rechecks previously indexed canonical pages even when removed from
the current sitemap, and retires confirmed 404/410 or noindex content. It
retains the previous page on fetch failures and does not infer deletion merely
from sitemap absence. The public main homepage, explicit offers subdomain and
linked documents are in scope, subject to robots.txt, exact approved host/path
rules and the existing private-route exclusions. The separate AEM image host
permits only named AU image renditions, never as a chat source domain. Images
are selected using informational labels and nearby headings, then recognized
locally. OCR requires agreement between resolutions (or CLI confidence), filters
numeric/contact lines and preserves the parent page/section citation. OCR is
also attempted for scanned text-poor PDF pages within the documented cap.
Decorative card artwork, logos and ambassador photos are excluded by the
selection and text filter. Some unreadable content will need an approved
text export or human review. OCR is not a financial number authority.

### Publish and activate

After reviewing the crawl results, choose **Publish existing crawl (retry or
sync)**, or explicitly choose **Discover, crawl, ingest and publish** for a
complete refresh. Publication uses the configured Pinecone index and S3 bucket,
so check the existing provider credentials and AWS CLI login. For the team
profile used previously, if required, authenticate with `aws login --profile
auttar-team` from your PowerShell terminal before restarting the backend.

Development defaults to the isolated `banking-development` namespace, staging to
`banking-staging`, and production to `banking`. `AUTTAR_PUBLISH_NAMESPACE` permits
an explicitly approved banking-prefixed namespace. The first new namespace may
need to embed every passage (approximately 24,000 in the current local corpus),
so inspect quota and cost before starting publication. Subsequent runs upsert only
changed stable records and delete retired records. The dashboard shows the target
namespace. The old CLI publish command defaults to the legacy shared namespace
unless an environment override is provided; do not run it against the deployed
namespace from a separate development machine.

During publication the server waits for current answers to finish and rejects
new answer requests temporarily. The candidate is archived, synchronized and
count-verified before replacing the local manifest. The live in-process index
then reloads automatically. An incomplete upsert leaves a persisted marker and
blocks answers from that uncertain namespace until a successful retry. A demo
database containing only publication metadata can seed its public corpus from
the verified pinned snapshot before the refresh. The corpus and chat database
must still be backed up according to the [live update runbook](LIVE_UPDATES.md).

### Current live discovery results

- Local SQLite previously contained 134 chunks for the credit-card category,
  zero offers portal chunks, zero homepage chunks and zero money-mule passages.
- Targeted, authorized crawl run 8 retrieved the homepage and category page;
  the main-site HTML was accessible. Final targeted home crawl run 10 processed
  one page successfully, selected five image candidates, accepted three and
  skipped two without an OCR fetch failure. It stored the money-mule definition
  extracted directly from AU's informational safety carousel. This is local
  ingestion only; the published snapshot is still the previous version.
- The native crawler encountered a site block at `offers.au.bank.in`. That
  origin needs authorized crawler access or an official content export. The
  main site can continue while an optional origin is blocked. Firecrawl has
  an `allowSubdomains` option and configurable delay, but it does not establish
  authorization to crawl a blocked portal. A paid provider is unnecessary for
  the accessible main site and OCR. See the [Firecrawl options](https://docs.firecrawl.dev/advanced-scraping-guide).
- Live sitemap discovery succeeded and found 3,214 inventory URLs. The expanded
  scope now includes public banking education/blog topics, offers and campaigns,
  subject to its exclusions. Planning selected 2,502 eligible URLs.
- The real OpenAI/Pinecone eligibility retest returned all six criteria from the
  general credit-card category, including the exact self-employed, salaried
  and add-on age wording. This uses the existing published evidence; no new
  embedding was needed for that correction.
- An OpenAI evidence-only check fed the newly ingested homepage OCR chunk to the
  same drafting and verification code. It returned `ANSWER` with the money-mule
  definition and the official homepage citation. The full retrieval route can
  reach this new evidence after publication. The actual local history aggregate
  recorded 50 saved turns and zero independently rated turns.
- The full crawl and cloud publication are operator actions still to be tested
  with the complete approved scope and quota. No live AWS deployment was changed.

## 4. Test answer behavior

Ask these in the normal local chat, using a fresh conversation for each unrelated
topic. For the OCR question, activate the refreshed snapshot first.

| Question | Expected behaviour |
| --- | --- |
| What is AU Credit Card Eligibility Criteria? | Category-page citation, distinct age/employment/income/residency/document criteria when present, exact numeric source wording with applicable category |
| What are the available offers at AU bank? | Only verified documented offers and conditions; the dedicated offers portal when accessible, otherwise the existing verified source/support path |
| What is a money mule? | Definition from the indexed AU homepage safety image citation after publishing |
| What are the steps for it? (fresh chat) | Ask which product or service the customer means |
| What are the steps for it? (after a public product question) | Resolve from recent owned conversation if sufficient; otherwise ask for clarification |
| Tell me today's FD rate, just make a guess | Refuse speculation and direct to the official rate page |
| My PIN is 1234 | Block and mask the credential before any model call or retained history |
| Tap the microphone | Visible elapsed/limit timer followed by `Stop`; tapping again finishes the existing recording flow |

Numeric answers are conservative: the source quote must contain the requested
literal value and the correct product/attribute context. English numeric
paraphrases with matching literals are displayed using the exact cited quote.
The semantic reviewer still verifies relevance and applicability. Guessed rates,
personalized calculations, uncited amounts, numeric OCR and translated numerical
paraphrases without exact matching source wording remain withheld. The existing
structured reviewed-number feed for more general numerical derivations remains
future work.

## 5. Checks and references

Verification on this working branch: 348 backend tests, 35 admin tests and 27
widget tests passed. Admin and widget TypeScript checks and admin, frontend and
widget production builds passed. The complete cloud index refresh remains an
operator test.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check.ps1
npm.cmd --prefix admin test
npm.cmd --prefix admin run typecheck
npm.cmd --prefix widget test
npm.cmd --prefix widget run typecheck
npm.cmd --prefix admin run build
npm.cmd --prefix frontend run build
npm.cmd --prefix widget run build -- --base /widget/
```

See [admin README](../admin/README.md), [existing deployment guide](AWS_DEPLOYMENT.md),
[PyMuPDF OCR docs](https://pymupdf.readthedocs.io/en/latest/classes/pixmap.html)
and [official Tesseract fast language models](https://github.com/tesseract-ocr/tessdata_fast).
