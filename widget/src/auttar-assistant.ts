// <auttar-assistant>: the small loader that a host page includes.
//
// It renders one launcher button inside a Shadow DOM. The chat panel (and the
// streaming client it uses) is fetched with a dynamic import() the first time
// someone opens the assistant, which keeps the code every page downloads small.
//
// Configuration comes from data-* attributes, read each time a question is sent:
//   data-api-base   API origin, e.g. https://api.example.com (default: same origin)
//   data-locale     en | hi | hinglish (default: en)
//   data-mock-path  fixture server only: ANSWER | GUIDE | CLARIFY | HAND_OFF | CANNOT_FIND

import type { ChatPanel, PanelConfig } from './chat-panel'
import { LOADER_STYLES } from './loader-styles'
import { isLocale, isPath } from './types'

export class AuttarAssistant extends HTMLElement {
  private readonly root: ShadowRoot
  private readonly launcher: HTMLButtonElement
  private panel: ChatPanel | null = null
  private loading: Promise<ChatPanel> | null = null

  constructor() {
    super()
    this.root = this.attachShadow({ mode: 'open' })
    const style = document.createElement('style')
    style.textContent = LOADER_STYLES
    this.launcher = document.createElement('button')
    this.launcher.type = 'button'
    this.launcher.className = 'launcher'
    this.launcher.textContent = 'Ask AUttar'
    this.launcher.setAttribute('aria-expanded', 'false')
    this.launcher.setAttribute('aria-controls', 'auttar-panel')
    this.launcher.addEventListener('click', () => {
      if (this.isOpen) this.close()
      else void this.open()
    })
    this.root.append(style, this.launcher)
  }

  get isOpen(): boolean {
    return this.launcher.getAttribute('aria-expanded') === 'true'
  }

  /** Current settings from the element's data-* attributes. */
  get config(): PanelConfig {
    const { apiBase = '', locale, mockPath } = this.dataset
    return {
      apiBase: apiBase.replace(/\/+$/, ''),
      locale: isLocale(locale) ? locale : 'en',
      mockPath: isPath(mockPath) ? mockPath : null,
    }
  }

  async open(): Promise<void> {
    let panel: ChatPanel
    try {
      panel = await this.loadPanel()
    } catch {
      this.loading = null
      this.launcher.textContent = 'AUttar could not load. Try again'
      return
    }
    this.launcher.textContent = 'Ask AUttar'
    panel.element.hidden = false
    this.launcher.setAttribute('aria-expanded', 'true')
    panel.focusInput()
  }

  close(): void {
    if (!this.panel) return
    this.panel.cancel()
    this.panel.element.hidden = true
    this.launcher.setAttribute('aria-expanded', 'false')
    this.launcher.focus()
  }

  disconnectedCallback(): void {
    this.panel?.cancel()
  }

  private loadPanel(): Promise<ChatPanel> {
    if (this.panel) return Promise.resolve(this.panel)
    this.loading ??= import('./chat-panel').then(({ ChatPanel }) => {
      const panel = new ChatPanel(
        () => this.config,
        () => this.close(),
      )
      this.panel = panel
      this.root.append(panel.element)
      return panel
    })
    return this.loading
  }
}

if (!customElements.get('auttar-assistant')) {
  customElements.define('auttar-assistant', AuttarAssistant)
}

declare global {
  interface HTMLElementTagNameMap {
    'auttar-assistant': AuttarAssistant
  }
}
