# AUttar widget: `<auttar-assistant>`

A TypeScript Web Component that a host page adds with one tag. It renders a launcher button inside a Shadow DOM and lazy-loads the chat panel the first time someone opens it. The panel sends `{message, locale}` to `POST /v1/chat`, shows "Checking sources…" at once, buffers the stream, and reveals the answer with its source links only after `done` reports `outcome: "ok"` (see `contracts/README.md`). The demo can use the fixture API on port 8001 or the local citation API on port 8000.

## Run the demo (Windows PowerShell)

You need Git, Python 3.11+ and Node.js 22.12 or newer (Node 24 LTS is fine). Run everything from a clone with the merged widget.

**Once, from the repo root:** create the Python environment for the fixture API.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements/dev.lock
```

**Terminal 1, repo root:** start the fixture API on `127.0.0.1:8001` and leave it running.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\mock.ps1
```

**Terminal 2, repo root:** install the exact locked packages and start the demo.

```powershell
Set-Location .\widget
npm.cmd ci
npm.cmd run dev
```

Open <http://127.0.0.1:5173>. Vite forwards `/v1/*` to the mock, so the browser sees one origin. Stop either server with Ctrl+C.

On Linux or macOS, use `make mock` (with the virtual environment active) for terminal 1, and `cd widget && npm ci && npm run dev` for terminal 2.

### Using the demo

1. Pick a fixture case: **Cited answer** (`ANSWER`) or **Refusal** (`CANNOT_FIND`). The demo sets `data-mock-path` on the element, and the widget sends it as the `X-AUttar-Mock-Path` header.
2. Optionally pick a reply language (English, Hindi, Hinglish).
3. Open the assistant with **Ask AUttar** (bottom right) or **Open the assistant**, type a question and press Enter.

The page also loads deliberately hostile CSS (serif fonts, pink links, `.panel { display: none !important }`) to show that host styles can't reach inside the Shadow DOM.

## Run against local Ollama

Build the AU snapshot and start the local citation API using the steps in the [project README](../README.md).
From this directory run:

```powershell
npm.cmd run dev -- --mode local-api
```

Open <http://127.0.0.1:5173>. This mode uses the port 8000 proxy and hides the fixture controls. The
current citation demo accepts the English question shown on the page. The widget waits for the same
verified answer and sources events in each mode.

## Other commands (from `widget/`)

| Command | What it does |
| --- | --- |
| `npm.cmd test` | Unit tests (Vitest): SSE parsing and verify-before-reveal rules |
| `npm.cmd run typecheck` | TypeScript type check, no output files |
| `npm.cmd run build` | Production build into `widget/dist/` (git-ignored) |
| `npm.cmd run preview` | Serves the build on <http://127.0.0.1:4173>, with the same `/v1` proxy |

## Embedding and configuration

```html
<auttar-assistant data-locale="en"></auttar-assistant>
<script type="module" src="…/auttar-assistant.js"></script>
```

| Attribute | Values | Default |
| --- | --- | --- |
| `data-api-base` | API origin, for example `https://api.example.com` | same origin |
| `data-locale` | `en`, `hi`, `hinglish` | `en` |
| `data-mock-path` | Fixture server only: `ANSWER`, `GUIDE`, `CLARIFY`, `HAND_OFF`, `CANNOT_FIND` | not sent |

Attributes are read each time a question is sent, so a page can change them at any time. A real deployment leaves `data-mock-path` off.

## How it is built

| File | Role |
| --- | --- |
| `src/auttar-assistant.ts` | The loader: defines the element, attaches the Shadow DOM, renders the launcher, and `import()`s the panel on first open |
| `src/chat-panel.ts` | The panel: labelled question box, Ask and Cancel, live status region, answer rendering, Try again |
| `src/chat-client.ts` | `fetch` + `response.body.getReader()`, event shape checks, buffering until `done`, joining claim source IDs to source records |
| `src/sse.ts` | Incremental SSE parser: streaming UTF-8 decode, keeps incomplete frames for the next read |
| `src/types.ts` | Types mirroring `contracts/` (the contract stays the source of truth) |
| `src/loader-styles.ts`, `src/panel-styles.ts` | Styles inside the Shadow DOM, split so the loader stays small |
| `index.html`, `src/main.ts` | The demo page and its fixture controls |

Safety and accessibility rules the code follows:

- Nothing from the server is shown until `done` reports `ok`. An error outcome, a dropped connection, Cancel, a malformed event, an answer not marked `verified`, a claim whose source ID has no matching source record, or a non-https source URL all discard the whole answer and offer **Try again**.
- Server text is set with `textContent`, never as HTML. Each distinct page or PDF appears once in the source list beneath the answer. With multiple sources, numbered references connect the statements to their source links. A shared section anchor is retained when all citations for that page point to the same section; citations to different sections use the full page URL.
- A refusal (`CANNOT_FIND`) shows its notice and never shows source links.
- Keyboard: Tab reaches the launcher, Enter opens the panel and focuses the question box, Enter asks, Tab reaches Cancel while a question is in flight, Escape closes the panel and returns focus to the launcher. Focus never drops to the page when a button hides or disables.
- Screen readers: the status line is `role="status"` (polite live region) and the answer area is `aria-live="polite"`. The answer carries `lang` (`en`, `hi`, or `hi-Latn` for Hinglish).
- Every interactive control is at least 44 px tall and has a visible focus ring.

### Loader size budget

From `npm.cmd run build` on 14 Dec 2026:

| Chunk | Size | gzip |
| --- | --- | --- |
| `index-*.js` (loader + demo wiring) | 5.79 kB | 2.52 kB |
| `chat-panel-*.js` (loaded on first open) | 12.78 kB | 4.94 kB |

A page that never opens the assistant downloads only the first chunk.

## What I tested (14 Dec 2026)

- **Repo baseline:** `make check` (the Linux equivalent of `scripts/check.ps1`): ignore checks pass, 34 of 34 contract tests pass.
- **Fixture API:** `/v1/health` returns 200; `ANSWER` streams `status, status, answer, sources, followups, done`; `CANNOT_FIND` streams the same events with a notice and empty sources.
- **Unit tests:** `npm test`, 16 of 16 pass. They cover frames split across reads, a Devanagari character split across reads, CRLF endings, the request body and header, reveal only after `done`, refusal without links, `done` with an error, a stream cut before `done`, an unresolved source ID, a non-https URL, an unverified answer, and Cancel.
- **Type check and build:** `npm run typecheck` clean; `npm run build` succeeds.
- **Browser checks** (Chrome, scripted with Playwright, against both `npm run dev` and `npm run preview`), 33 of 33 pass:
  - The panel code is not downloaded until the assistant opens.
  - Cited answer: "Checking sources…" shows at once; nothing renders while `answer` and `sources` arrive; the answer appears only after `done`, with **Fixture savings account** as the link text beside the claim.
  - Refusal: the notice shows and no source links remain.
  - Keyboard: Tab to the launcher, Enter to open, Enter to ask, Tab to Cancel and Enter to cancel, Escape to close.
  - Cancel: partial content is discarded, focus returns to the question box, the question stays in the box, nothing appears later, and **Try again** works.
  - A connection dropped mid-stream and a stopped mock server both show a retry message with no partial answer; after the mock restarts, **Try again** works.
  - Hindi answer is tagged `lang="hi"` with the Hindi source title as the link.
  - Hostile host CSS does not change the widget.
  - axe-core finds no WCAG 2.1 A/AA violations in the widget with an answer on screen.
  - The panel fits a 390 px wide phone screen.

## Not done yet

- `GUIDE`, `CLARIFY` and `HAND_OFF` were checked once in the browser (each shows its text with the cited page title as the link) but have no automated test. `CLARIFY` options show as a cited list, not as clickable choices.
- UI strings are English only; the answer itself follows the selected locale.
- No library-mode build for a `<script>` snippet or npm package yet, and no voice input.
- The browser checks are not in CI yet.
