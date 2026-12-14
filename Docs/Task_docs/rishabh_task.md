# Rishabh · widget task

Build a local demo of the AUttar chat widget against the existing fixture API. Your work branch is `rishabh/interface-mock-chat`. Its PR base is `main`. Send your draft PR link, run instructions, and evidence for a cited answer and a refusal. The fixture API supplies everything needed for this task, including sample sources.

## 1. Get access and clone a fresh copy

1. Sign in to GitHub with the account Harshal invited. Accept the collaborator invitation if GitHub shows one.
2. Open [the AUtter repository](https://github.com/harshalpatil-IITGN/AUtter). If it shows a 404 while you are signed in, confirm that you accepted the invitation for the correct account.
3. Open **Windows PowerShell**. Check Git, Python 3.11 or newer, and Node.js LTS (which includes npm).

```powershell
git --version
python --version
node --version
npm.cmd --version
```

4. Clone into a new folder. Pick another unused folder name if `AUtter` already exists in Documents.

```powershell
Set-Location ([Environment]::GetFolderPath('MyDocuments'))
git clone https://github.com/harshalpatil-IITGN/AUtter.git AUtter
Set-Location .\AUtter
git fetch origin
git switch -c rishabh/interface-mock-chat --track origin/rishabh/interface-mock-chat
git branch --show-current
git remote -v
```

The current branch should be `rishabh/interface-mock-chat` and `origin` should end in `harshalpatil-IITGN/AUtter.git`. If Git cannot find the remote branch, check that Harshal has published the task branch. Open the cloned AUtter folder in VS Code using **File → Open Folder**.

## 2. Set up Python and check the baseline

In the VS Code terminal, select PowerShell and run these commands from the root of your new clone.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements/dev.lock
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check.ps1
```

The check should end with a passing pytest summary. These commands use the virtual environment directly, so activation is optional. Keep the terminal output handy for your PR.

## 3. Open the interface instructions

Read these paths in VS Code from your clone. If you received this guide separately, use the paths as filenames relative to the AUtter folder.

- [widget/AGENTS.md](../../widget/AGENTS.md) for the TypeScript Web Component, Shadow DOM, and accessibility.
- [contracts/README.md](../../contracts/README.md) for the mock and the event order.
- [contracts/openapi.yaml](../../contracts/openapi.yaml) for `POST /v1/chat` and [contracts/chat-stream.schema.json](../../contracts/chat-stream.schema.json) for each event.
- [contracts/answer.schema.json](../../contracts/answer.schema.json) for claims, source IDs, and refusal notices.

Keep your changes under `widget/` and `demo/`. Use the fixture API at port 8001 for this handoff.

## 4. Start the mock in terminal 1

From the repo root:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\mock.ps1
```

Leave that terminal running. In **a second PowerShell terminal** at the repo root, confirm the API works.

```powershell
curl.exe -i http://127.0.0.1:8001/v1/health

$r = Invoke-WebRequest -UseBasicParsing -Uri http://127.0.0.1:8001/v1/chat -Method Post -ContentType 'application/json' -Headers @{'X-AUttar-Mock-Path'='ANSWER'} -Body '{"message":"What does the fixture say?","locale":"en"}'
$r.Content
```

Expect HTTP 200 for health and a chat stream containing `status`, `status`, `answer`, `sources`, `followups` and `done`. To see a refusal, repeat the chat command with the header value changed from `ANSWER` to `CANNOT_FIND`.

## 5. Build the widget and demo in terminal 2

1. In VS Code, open `widget/`. Keep its existing `AGENTS.md`.
2. If the folder has no `package.json`, create a small Vite setup from the repo root.

   ```powershell
   Set-Location .\widget
   npm.cmd init -y
   npm.cmd install --save-dev vite typescript
   npm.cmd pkg set 'scripts.dev=vite --host 127.0.0.1 --port 5173 --strictPort' 'scripts.build=vite build'
   ```

3. Create `widget/vite.config.ts` so browser requests to the Vite origin can reach the mock.

   ```typescript
   import { defineConfig } from 'vite'

   export default defineConfig({
     server: { proxy: { '/v1': 'http://127.0.0.1:8001' } },
   })
   ```

4. Create `widget/index.html` as the demo entry point. Give it an `<auttar-assistant>` element and load `/src/main.ts` as a module. Build the widget in `widget/src/` as a Web Component with Shadow DOM and a small entry point that loads the chat panel when opened.
5. Use a label for the question input, a keyboard-accessible submit action, and an ARIA live region for checking and answer status. In the demo, offer two clearly labelled fixture cases, a cited answer and a refusal.
6. Submit `{message, locale}` with `fetch('/v1/chat', …)` and pass the selected `X-AUttar-Mock-Path` only for fixture testing. Because chat uses POST, read the response with `response.body.getReader()`, decode UTF-8 incrementally, and keep incomplete SSE frames for the next read.
7. Show checking status immediately. Buffer `answer`, `sources` and `followups` until `done` reports `outcome: "ok"`. Then display the answer and links together. Join claim source IDs to the returned source records and use the source title as the link text. Render fixture text safely as text. Show `notice` for refusals. On a connection failure or Cancel, discard partial content and let the user retry.
8. With the mock still running in terminal 1, run these from `widget/`.

   ```powershell
   npm.cmd run dev
   ```

   Open [the local demo](http://127.0.0.1:5173) in a browser. You can stop Vite with Ctrl+C. Run `npm.cmd run build` from the same folder before submitting.

## 6. Show that it works and submit

1. Try a cited response. Check that no answer appears until the stream finishes and that the source title is visible beside the answer.
2. Try a refusal. Check that it shows a notice with no leftover source links. Try the keyboard and the Cancel action. If testing an interruption by stopping the mock, use your own mock terminal.
3. Add `widget/README.md` with the exact commands to run your demo and a short list of what you tested. Keep your `package-lock.json` with the source so the reviewer can use `npm.cmd ci`.
4. Return to the repo root and review the files you are about to submit. If you added files under demo/, stage those explicitly too.

   ```powershell
   Set-Location ..
   git status --short
   git add -- widget
   git diff --cached --stat
   git diff --cached --check
   git commit -m "Build the mock-backed AUttar chat widget"
   git push -u origin rishabh/interface-mock-chat
   ```

   If Git requests your identity, set `git config user.name "Your Name"` and `git config user.email "Your GitHub commit email"` in this clone, then retry the commit.

5. On GitHub, open **Pull requests → New pull request**. Choose base `main` and compare `rishabh/interface-mock-chat`, then create a **draft pull request**. Include the local run steps, your test results, and a screenshot or short clip of the fixture answer and refusal. Share the link with Harshal for review.
