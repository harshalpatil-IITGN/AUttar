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
  hint: 'Press Enter to ask. Never type OTPs, PINs, passwords or account numbers. AI may make mistakes. Verify important banking details on AU’s official website.',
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
    <div class="composer">
      <input id="auttar-question" name="question" type="text" maxlength="2000" autocomplete="off"
        aria-describedby="auttar-hint" />
      <button type="button" class="voice secondary icon-button" aria-pressed="false" aria-label="Tap to talk" title="Tap to talk">
        <svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="9" y="3" width="6" height="12" rx="3"/><path d="M5 11v1a7 7 0 0 0 14 0v-1M12 19v3M9 22h6"/></svg><span class="voice-label" hidden></span>
      </button>
      <button type="submit" class="ask icon-button" aria-label="Ask" title="Ask"><svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M5 12l7-7 7 7"/></svg></button>
      <button type="button" class="cancel secondary icon-button" aria-label="Cancel request" title="Cancel request" hidden><svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="6" width="12" height="12" rx="2"/></svg></button>
    </div>
    <p class="hint" id="auttar-hint"></p>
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
    this.cancelButton = $('.cancel')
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
      this.setVoiceLabel('Cancel recording', 'Cancel')
      this.voiceButton.setAttribute('aria-pressed', 'true')
      this.askButton.disabled = true
      const config = this.getConfig()
      void this.voice.record(config.apiBase, 'transcribe', text => {
        if (generation !== this.voiceGeneration) return
        this.setStatus(text)
        if (text.startsWith('Transcribing')) {
          this.voiceState = 'transcribing'
          this.setVoiceLabel('Transcribing…', '…')
          this.voiceButton.disabled = true
          this.voiceButton.setAttribute('aria-pressed', 'false')
        }
      }, (seconds, limit) => {
        if (generation !== this.voiceGeneration) return
        this.voiceState = 'recording'
        this.setVoiceLabel(`Stop recording · ${seconds}/${limit}s`, `${seconds}/${limit}s Stop`)
      })
        .then(text => {
          if (generation === this.voiceGeneration && text !== null) {
            if (/\[Sensitive question omitted\]|\[MASKED\]/i.test(text)) {
              this.setStatus('Sensitive speech was omitted. Please ask again without private details.')
            } else {
              this.input.value = displayQuestion(text).slice(0, this.input.maxLength)
              this.setStatus('Review the transcript, then press Ask. Never share OTPs, PINs or account details.')
            }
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
    this.setVoiceLabel('Tap to talk')
    this.voiceButton.setAttribute('aria-pressed', 'false')
    this.voiceButton.disabled = this.controller !== null
    this.askButton.disabled = this.controller !== null
  }

  private setVoiceLabel(label: string, visible = ''): void {
    this.voiceButton.setAttribute('aria-label', label)
    this.voiceButton.title = label
    const text = this.voiceButton.querySelector<HTMLElement>('.voice-label')!
    text.textContent = visible
    text.hidden = !visible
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
    if (question.length > this.input.maxLength) {
      this.setStatus(`Please keep your question within ${this.input.maxLength} characters.`)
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
    this.askButton.hidden = busy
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
    const multiPart = /^\d+\.\s/.test(view.notice ?? '') || view.items.some(item => /^\d+\.\s/.test(item.text))
    if (view.notice && !multiPart) {
      const plainNotice = view.path === 'GUIDE' && !view.items.length
      block.append(el('p', plainNotice ? '' : 'notice', view.notice.replace(/indexed AU (?:pages|sources)/gi, 'AU pages')))
    }

    if (view.items.length || multiPart) {
      const list = view.path === 'GUIDE' ? el('ol', 'claims steps') : el('ul', 'claims')
      const { sources, references } = groupCitations(view.items)
      const groups = new Map<number, HTMLElement[]>()
      const unnumbered: HTMLElement[] = []
      const add = (text: string, node: HTMLElement) => {
        const part = /^(\d+)\.\s+/.exec(text)
        if (!multiPart || !part) {
          unnumbered.push(node)
          return
        }
        const number = Number(part[1])
        if (!groups.has(number)) groups.set(number, [])
        groups.get(number)!.push(node)
      }
      for (const [index, item] of view.items.entries()) {
        const li = el('li')
        const claim = el('p', '', multiPart ? item.text.replace(/^\d+\.\s+/, '') : item.text)
        if (sources.length > 1) {
          claim.append(' ', el('sup', 'citation-reference', `[${references[index].join(', ')}]`))
        }
        li.append(claim)
        add(item.text, li)
      }
      if (multiPart) {
        for (const line of (view.notice ?? '').split('\n').filter(Boolean)) {
          const li = el('li')
          li.append(el('p', 'notice', line.replace(/^\d+\.\s+/, '')))
          add(line, li)
        }
        for (const [number, items] of [...groups.entries()].sort((a, b) => a[0] - b[0])) {
          const section = el('section', 'answer-part')
          section.append(el('h3', '', `${number}.`))
          const partList = el('ul', 'claims')
          partList.append(...items)
          section.append(partList)
          block.append(section)
        }
      }
      if (unnumbered.length) {
        list.append(...unnumbered)
        block.append(list)
      }
      if (sources.length) {
        const cite = el('div', 'cite', sources.length > 1 ? STRINGS.sourcesPrefix : STRINGS.sourcePrefix)
        for (const source of sources) {
          const line = el('p', '', sources.length > 1 ? `[${source.number}] ` : '')
          const link = el('a', '', source.title)
          link.setAttribute('href', source.href)
          link.setAttribute('target', '_blank')
          link.setAttribute('rel', 'noopener noreferrer')
          link.addEventListener('click', () => this.showSourceLoading())
          if (view.path === 'HAND_OFF') link.classList.add('support-link')
          line.append(link)
          cite.append(line)
        }
        block.append(cite)
      }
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

  private showSourceLoading(): void {
    const loading = el('span', 'source-loading')
    loading.setAttribute('role', 'status')
    loading.setAttribute('aria-label', 'Opening AU source in a new tab')
    if (this.element.querySelector('.source-loading')) return
    this.element.append(loading)
    // Cross-origin new-tab loads cannot be observed. Show brief visual feedback
    // while the browser opens the authentic source normally.
    window.setTimeout(() => loading.remove(), 1400)
  }
}

/** Hide identifiers in the visible question while keeping conversation text legible. */
export function displayQuestion(question: string): string {
  const normalized = question.normalize('NFKC').replace(/\p{Cf}/gu, '')
  if (/\b(?:otp|one[\s-]+time (?:pin|password|code)|pin|cvv|cvc|aadhaar|aadhar|account[\s-]+(?:number|no)|card[\s-]+(?:number|no)|password|passcode)\b|ओटीपी|पासवर्ड|पिन|सीवीवी|आधार|खाता\s*(?:संख्या|नंबर)|ઓટીપી|પાસવર્ડ|પિન|આધાર|ખાતા\s*નંબર/iu.test(normalized)) {
    return '[hidden] Sensitive question'
  }
  const text = normalized.replace(/[\w.+-]+@[\w.-]+\.\w+/gu, '[hidden]')
  return text.replace(/\p{Nd}(?:[\s,.()+/\-]*\p{Nd})*/gu, (value, offset: number) => {
    const digits = value.match(/\p{Nd}/gu)?.length ?? 0
    const quantity = /(?:₹|\b(?:rs\.?|inr|rupees?))\s*$/iu.test(text.slice(0, offset)) ||
      /^\s*(?:%|(?:[-–]\s*)?(?:years?|yrs?|months?|days?|weeks?|hours?|wheeler|percent(?:age)?|rupees?|inr|lakhs?|crores?|thousand|वर्ष|साल|महीने?|दिन|प्रतिशत|रुपये|रुपए|वर्षे|महिने?|दिवस|टक्के|વર્ષ|મહિના|દિવસ|ટકા|રૂપિયા)(?!\p{L}))/iu.test(text.slice(offset + value.length))
    const publicApp = value === '0101' && /\bAU\s*$/i.test(text.slice(0, offset))
    return /^\p{Nd}+(?:,\p{Nd}+)*(?:\.\p{Nd}+)?$/u.test(value) && digits <= 8 && (digits <= 2 || quantity || publicApp) ? value : '[hidden]'
  })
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
