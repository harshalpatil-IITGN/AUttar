import './style.css'
import { ChatPanel } from '../../widget/src/chat-panel'
import { LOADER_STYLES } from '../../widget/src/loader-styles'
const host = document.querySelector<HTMLElement>('#chat')!
const shadow = host.attachShadow({ mode: 'open' })
const style = document.createElement('style')
style.textContent = LOADER_STYLES + ':host {height:100%; min-height:0;} .panel.fullpage {position:relative; inset:auto; width:100%; max-height:none; height:100%; border:0; border-radius:0; box-shadow:none;} .panel.fullpage header {display:none} .fullpage .body {padding:28px max(24px, calc((100% - 860px)/2));} .fullpage form {padding:10px max(16px, calc((100% - 860px)/2)); border-top:1px solid #e7ddec;} .fullpage .message {max-width:90%;} .fullpage .status:empty {display:none;}'
shadow.append(style)
const historySection = document.querySelector<HTMLElement>('.history')!
const historyList = document.querySelector<HTMLUListElement>('#history-list')!
const historyStatus = document.querySelector<HTMLElement>('#history-status')!
const historyBase = '/v1/history/sessions'
let activeId: string | undefined
let generation = 0
let listing = 0
let creation: Promise<string> | undefined
let creationQueue: Promise<unknown> = Promise.resolve()
let opening: Promise<void> = Promise.resolve()

async function historyRequest(path = '', method = 'GET'): Promise<Response> {
  const response = await fetch(historyBase + path, { method, cache: 'no-store' })
  if (!response.ok) throw new Error('History request failed')
  return response
}

async function session(signal: AbortSignal): Promise<string> {
  const current = generation
  await opening
  if (signal.aborted || current !== generation) throw new DOMException('Cancelled', 'AbortError')
  if (activeId) return activeId
  if (!creation) {
    const pending = creationQueue.then(async () => {
      if (current !== generation) throw new DOMException('Cancelled', 'AbortError')
      const data = await (await historyRequest('', 'POST')).json()
      if (typeof data.id !== 'string') throw new Error('Missing session ID')
      if (current === generation) activeId = data.id
      return data.id as string
    })
    creationQueue = pending.catch(() => undefined)
    creation = pending
    void pending.finally(() => { if (creation === pending) creation = undefined }).catch(() => undefined)
  }
  return creation
}

async function refreshHistory(): Promise<void> {
  const current = ++listing
  try {
    const { sessions } = await (await historyRequest()).json() as {
      sessions: { id: string; title: string }[]
    }
    if (current !== listing) return
    historyStatus.textContent = sessions.length ? '' : 'No saved chats yet.'
    historyList.replaceChildren(...sessions.map(({ id, title }) => {
      const row = document.createElement('li')
      const open = document.createElement('button')
      open.textContent = title
      if (id === activeId) open.setAttribute('aria-current', 'true')
      open.addEventListener('click', () => {
        const selected = resetConversation()
        historyStatus.textContent = 'Opening chat…'
        opening = (async () => {
          try {
            const { turns } = await (await historyRequest('/' + encodeURIComponent(id))).json()
            if (selected !== generation) return
            panel.restore(turns)
            activeId = id
            void refreshHistory()
          } catch {
            if (selected === generation) historyStatus.textContent = 'Could not open this chat.'
          }
        })()
      })
      const remove = document.createElement('button')
      remove.textContent = 'Delete'
      remove.setAttribute('aria-label', 'Delete chat: ' + title)
      remove.addEventListener('click', async () => {
        if (!window.confirm('Delete this saved chat?')) return
        try {
          await historyRequest('/' + encodeURIComponent(id), 'DELETE')
          if (activeId === id) resetConversation()
          void refreshHistory()
        } catch {
          historyStatus.textContent = 'Could not delete this chat.'
        }
      })
      row.append(open, remove)
      return row
    }))
  } catch {
    if (current === listing) historyStatus.textContent = 'Could not load saved chats.'
  }
}

function resetConversation(): number {
  activeId = undefined
  creation = undefined
  opening = Promise.resolve()
  panel.reset()
  return ++generation
}

const panel = new ChatPanel(() => ({
  apiBase: '', locale: 'en', mockPath: null, fullPage: true,
  ...(__AUTTAR_USE_LOCAL_API__ ? { session, onSaved: () => void refreshHistory() } : {}),
}), () => {})
shadow.append(panel.element)
panel.reset()
document.querySelector('#new-chat')!.addEventListener('click', () => {
  resetConversation()
  if (__AUTTAR_USE_LOCAL_API__) void refreshHistory()
  panel.focusInput()
})
for (const button of document.querySelectorAll<HTMLButtonElement>('[data-question]')) button.addEventListener('click', () => void panel.ask(button.dataset.question!))
window.addEventListener('pagehide', () => panel.cancel())
if (__AUTTAR_USE_LOCAL_API__) {
  historySection.hidden = false
  void refreshHistory()
}
