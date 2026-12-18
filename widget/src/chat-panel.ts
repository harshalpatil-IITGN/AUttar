// The chat panel. The loader (auttar-assistant.ts) imports this file only when
// the user first opens the assistant, so pages that never open it never
// download it.
//
// Safety rule: text from the server is only ever placed with `textContent` or
// as an attribute value, never as HTML, so a fixture (or a crawled page) can't
// inject markup or scripts into the widget.

import { ChatError, collectVerified, groupCitations, savedTurn, streamChat, toView, type AnswerView } from './chat-client'
import { PANEL_STYLES } from './panel-styles'
import { VoiceInput } from './voice'
import type { AnswerPath, Locale } from './types'

export interface PanelConfig {
  apiBase: string
  locale: Locale
  mockPath: AnswerPath | null
  fullPage?: boolean
  session?: (signal: AbortSignal) => Promise<string>
  onSaved?: () => void
}

const STRINGS = {
  title: 'AUttar',
  subtitle: "Answers only from AU's website, with sources.",
  close: 'Close',
  closeLabel: 'Close the AUttar assistant',
  label: 'Your question',
  hint: 'Press Enter to ask. Never type OTPs, PINs, passwords or account numbers.',
  ask: 'Ask',
  cancel: 'Cancel',
  retry: 'Try again',
  empty: 'Type a question first.',
  checking: 'Checking sources…',
  verified: 'Sources verified. Preparing the answer…',
  cancelled: 'Cancelled. Nothing was shown. Your question is still in the box.',
  offline: "Couldn't reach AUttar, so nothing was shown. Check the connection and try again.",
  unverified: "AUttar couldn't verify an answer, so nothing was shown. Please try again.",
  asked: 'You asked: ',
  fixture: 'Fixture data (not real AU content)',
  sourcePrefix: 'Source: ',
  sourcesPrefix: 'Sources: ',
  related: 'Related questions',
}

const LANG_TAG: Record<Locale, string> = { en: 'en', hi: 'hi', hinglish: 'hi-Latn' }

const TEMPLATE = `
<section class="panel" id="auttar-panel" aria-labelledby="auttar-title">
  <header>
    <div>
      <h2 id="auttar-title"></h2>
      <p class="subtitle"></p>
    </div>
    <button type="button" class="close"></button>
  </header>
  <div class="body">
    <div class="result" aria-live="polite"></div>
    <div class="retry-row" hidden><button type="button" class="retry secondary"></button></div>
  </div>
  <form novalidate>
    <p class="status" role="status" aria-live="polite"></p>
    <label for="auttar-question"></label>
    <input id="auttar-question" name="question" type="text" maxlength="2000" autocomplete="off"
      aria-describedby="auttar-hint" />
    <p class="hint" id="auttar-hint"></p>

    <div class="actions">
      <button type="submit" class="ask"></button>
      <button type="button" class="voice secondary" aria-pressed="false">Tap to talk</button>
      <button type="button" class="cancel secondary" hidden></button>
    </div>
  </form>
</section>`

export class ChatPanel {
  readonly element: HTMLElement
  private readonly status: HTMLElement
  private readonly result: HTMLElement
  private readonly retryRow: HTMLElement
  private readonly input: HTMLInputElement
  private readonly askButton: HTMLButtonElement
  private readonly cancelButton: HTMLButtonElement
  private readonly voiceButton: HTMLButtonElement
  private controller: AbortController | null = null
  private lastQuestion = ''
  private readonly voice = new VoiceInput()
  private voiceGeneration = 0
  private voiceState: 'idle' | 'preparing' | 'recording' | 'transcribing' = 'idle'

  constructor(
    private readonly getConfig: () => PanelConfig,
    private readonly onClose: () => void,
  ) {
    const template = document.createElement('template')
    template.innerHTML = TEMPLATE // constant markup only; no server text here
    this.element = template.content.firstElementChild!.cloneNode(true) as HTMLElement
    const style = document.createElement('style')
    style.textContent = PANEL_STYLES
    this.element.prepend(style)

    const $ = <T extends Element>(selector: string) => this.element.querySelector<T>(selector)!
    $('h2').textContent = STRINGS.title
    const logo = document.createElement('img')
    logo.src = '/brand/autter-logo.svg'
    logo.alt = 'AUtter ? Your questions. AU answers.'
    logo.className = 'brand-logo'
    $('header div').prepend(logo)
    $('h2').setAttribute('hidden', '')
    $('.subtitle').setAttribute('hidden', '')
    if (this.getConfig().fullPage) this.element.classList.add('fullpage')
    $('.subtitle').textContent = STRINGS.subtitle
    const close = $<HTMLButtonElement>('.close')
    close.textContent = STRINGS.close
    close.setAttribute('aria-label', STRINGS.closeLabel)
    $('label').textContent = STRINGS.label
    $('.hint').textContent = STRINGS.hint
    this.status = $('.status')
    this.result = $('.result')
    this.retryRow = $('.retry-row')
    this.input = $('input')
    this.askButton = $('.ask')
    this.askButton.textContent = STRINGS.ask
    this.cancelButton = $('.cancel')
    this.cancelButton.textContent = STRINGS.cancel
    this.voiceButton = $('.voice')
    this.voiceButton.addEventListener('click', () => {
      if (this.controller || this.voiceState === 'transcribing') return
      if (this.voiceState === 'preparing') {
        this.cancelVoice()
        this.setStatus('Microphone cancelled.')
        return
      }
      if (this.voiceState === 'recording') {
        this.voice.stop()
        return
      }
      const generation = ++this.voiceGeneration
      this.voiceState = 'preparing'
      this.voiceButton.textContent = 'Cancel recording'
      this.voiceButton.setAttribute('aria-pressed', 'true')
      this.askButton.disabled = true
      const config = this.getConfig()
      void this.voice.record(config.apiBase, 'transcribe', text => {
        if (generation !== this.voiceGeneration) return
        this.setStatus(text)
        if (text.startsWith('Transcribing')) {
          this.voiceState = 'transcribing'
          this.voiceButton.textContent = 'Transcribing…'
          this.voiceButton.disabled = true
          this.voiceButton.setAttribute('aria-pressed', 'false')
        }
      }, (seconds, limit) => {
        if (generation !== this.voiceGeneration) return
        this.voiceState = 'recording'
        this.voiceButton.textContent = `Stop · ${seconds}/${limit}s`
      })
        .then(text => {
          if (generation === this.voiceGeneration && text !== null) {
            this.input.value = displayQuestion(text)
            this.setStatus('Review the transcript, then press Ask. Never share OTPs, PINs or account details.')
          }
        }).finally(() => {
          if (generation === this.voiceGeneration) this.resetVoiceButton()
        })
    })
    const retry = $<HTMLButtonElement>('.retry')
    retry.textContent = STRINGS.retry

    $('form').addEventListener('submit', (event) => {
      event.preventDefault()
      void this.ask(this.input.value)
    })
    this.cancelButton.addEventListener('click', () => this.cancel())
    retry.addEventListener('click', () => void this.ask(this.lastQuestion))
    close.addEventListener('click', () => this.onClose())
    this.element.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') {
        event.stopPropagation()
        this.onClose()
      }
    })
  }

  reset(): void {
    this.cancel()
    this.controller = null
    this.setBusy(false)
    this.retryRow.hidden = true
    this.result.replaceChildren()
    this.input.value = ''
    this.lastQuestion = ''
    this.setStatus('')
  }

  restore(turns: unknown[]): void {
    const views = turns.map(savedTurn)
    this.reset()
    this.setStatus('')
    for (const { question, view } of views) this.render(question, view)
  }

  focusInput(): void {
    this.input.focus()
  }

  /** Stops the request in flight, if any. Partial content is discarded. */
  cancel(): void {
    if (this.voiceState !== 'idle') this.setStatus('')
    this.cancelVoice()
    this.controller?.abort()
  }

  private resetVoiceButton(): void {
    this.voiceState = 'idle'
    this.voiceButton.textContent = 'Tap to talk'
    this.voiceButton.setAttribute('aria-pressed', 'false')
    this.voiceButton.disabled = this.controller !== null
    this.askButton.disabled = this.controller !== null
  }

  private cancelVoice(): void {
    this.voiceGeneration++
    this.voice.cancel()
    this.resetVoiceButton()
  }

  async ask(raw: string): Promise<void> {
    const question = raw.trim()
    if (!question) {
      this.setStatus(STRINGS.empty)
      this.input.focus()
      return
    }

    this.cancelVoice()
    this.controller?.abort() // a new question replaces any older one
    const controller = new AbortController()
    this.controller = controller
    this.lastQuestion = question
    this.retryRow.hidden = true
    this.setBusy(true)
    this.setStatus(STRINGS.checking) // shown at once, before the network replies

    const config = this.getConfig()
    try {
      const sessionId = await config.session?.(controller.signal)
      if (controller.signal.aborted) return
      const verified = await collectVerified(
        streamChat(
          { message: question, locale: config.locale, session_id: sessionId },
          { apiBase: config.apiBase, mockPath: config.mockPath, signal: controller.signal },
        ),
        (stage) => {
          if (this.controller === controller) this.setStatus(stage === 'verified' ? STRINGS.verified : STRINGS.checking)
        },
      )
      if (this.controller !== controller) return
      const view = toView(verified) // throws if any citation fails to resolve
      this.render(question, view)
      this.setStatus('')
      this.input.value = ''
      config.onSaved?.()
    } catch (error) {
      if (this.controller !== controller) return // a newer question took over
      if (controller.signal.aborted) {
        this.setStatus(STRINGS.cancelled)
      } else {
        const code = error instanceof ChatError ? error.code : 'unexpected_error'
        console.warn('[auttar] chat failed:', code)
        this.setStatus(isConnectionProblem(code) ? STRINGS.offline : STRINGS.unverified)
      }
      // collectVerified discards partial responses. Preserve earlier completed turns.
      this.retryRow.hidden = false
    } finally {
      if (this.controller === controller) {
        this.controller = null
        this.setBusy(false)
      }
    }
  }

  private setStatus(text: string): void {
    this.status.textContent = text
  }

  private setBusy(busy: boolean): void {
    // A focused button that becomes disabled or hidden drops keyboard focus to
    // the page, so hand focus to the control that takes its place.
    const moveFrom = busy ? this.askButton : this.cancelButton
    const hadFocus = moveFrom.matches(':focus')
    this.status.dataset.busy = String(busy)
    this.result.setAttribute('aria-busy', String(busy))
    this.askButton.disabled = busy
    this.voiceButton.disabled = busy
    this.cancelButton.hidden = !busy
    if (hadFocus) (busy ? this.cancelButton : this.input).focus()
  }

  /** Builds the whole answer off-screen, then swaps it in at once. */
  private render(question: string, view: AnswerView): void {
    const turn = el('div', 'turn')
    const asked = el('div', 'message user-message')
    asked.setAttribute('role', 'group')
    asked.setAttribute('aria-label', 'Your message')
    asked.lang = LANG_TAG[view.language]
    asked.append(el('p', '', displayQuestion(question)))
    turn.append(asked)
    const block = document.createElement('div')
    block.className = 'message assistant-message answer'
    block.setAttribute('role', 'group')
    block.setAttribute('aria-label', 'AUttar answer')
    block.lang = LANG_TAG[view.language]
    block.dataset.path = view.path

    if (view.fixture) {
      block.append(el('span', 'tag', STRINGS.fixture))
    }
    if (view.notice) {
      const plainNotice = view.path === 'GUIDE' && !view.items.length
      block.append(el('p', plainNotice ? '' : 'notice', view.notice.replace(/indexed AU (?:pages|sources)/gi, 'AU pages')))
    }

    if (view.items.length) {
      const list = view.path === 'GUIDE' ? el('ol', 'claims steps') : el('ul', 'claims')
      const { sources, references } = groupCitations(view.items)
      for (const [index, item] of view.items.entries()) {
        const li = el('li')
        const claim = el('p', '', item.text)
        if (sources.length > 1) {
          claim.append(' ', el('sup', 'citation-reference', `[${references[index].join(', ')}]`))
        }
        li.append(claim)
        list.append(li)
      }
      block.append(list)
      const cite = el('div', 'cite', sources.length > 1 ? STRINGS.sourcesPrefix : STRINGS.sourcePrefix)
      for (const source of sources) {
        const line = el('p', '', sources.length > 1 ? `[${source.number}] ` : '')
        const link = el('a', '', source.title)
        link.setAttribute('href', source.href)
        link.setAttribute('target', '_blank')
        link.setAttribute('rel', 'noopener noreferrer')
        if (view.path === 'HAND_OFF') link.classList.add('support-link')
        line.append(link)
        cite.append(line)
      }
      block.append(cite)
    }

    if (view.followups.length) {
      const section = el('div', 'followups')
      section.append(el('h3', '', STRINGS.related))
      const list = el('ul')
      for (const text of view.followups) {
        const button = el('button', 'secondary', text)
        button.setAttribute('type', 'button')
        button.addEventListener('click', () => {
          this.input.value = text
          void this.ask(text)
        })
        const li = el('li')
        li.append(button)
        list.append(li)
      }
      section.append(list)
      block.append(section)
    }

    turn.append(block)
    this.result.append(turn)
    this.element.querySelector('.body')!.scrollTop = this.element.querySelector('.body')!.scrollHeight
  }
}

/** Hide identifiers in the visible question while keeping conversation text legible. */
export function displayQuestion(question: string): string {
  return question.normalize('NFKC').replace(/\p{Cf}/gu, '')
    .replace(/[\w.+-]+@[\w.-]+\.\w+/gu, '[hidden]')
    .replace(/\p{Nd}(?:[\s,.()+/\-]*\p{Nd})*/gu, '[hidden]')
}

function el<K extends keyof HTMLElementTagNameMap>(tag: K, className = '', text = ''): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag)
  if (className) node.className = className
  if (text) node.textContent = text
  return node
}

function isConnectionProblem(code: string): boolean {
  return code === 'network_error' || code === 'stream_ended_early' || code === 'empty_body' || code.startsWith('http_')
}
