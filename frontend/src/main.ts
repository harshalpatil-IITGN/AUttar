import './style.css'
import { ChatPanel } from '../../widget/src/chat-panel'
import { LOADER_STYLES } from '../../widget/src/loader-styles'
import type { Locale } from '../../widget/src/types'
let locale: Locale = 'en'
const host = document.querySelector<HTMLElement>('#chat')!
const shadow = host.attachShadow({ mode: 'open' })
const style = document.createElement('style')
style.textContent = LOADER_STYLES + ':host {height:100%; min-height:0;} .panel.fullpage {position:relative; inset:auto; width:100%; max-height:none; height:100%; border:0; border-radius:0; box-shadow:none;} .panel.fullpage header {display:none} .fullpage .body {padding:28px max(24px, calc((100% - 860px)/2));} .fullpage form {padding:20px max(24px, calc((100% - 860px)/2)); border-top:1px solid #e7ddec;} .fullpage .message {max-width:90%;} .fullpage .status:empty {display:none;}'
shadow.append(style)
const panel = new ChatPanel(() => ({apiBase:'', locale, mockPath:null, fullPage:true}), () => {})
shadow.append(panel.element)
panel.reset()
document.querySelector('#new-chat')!.addEventListener('click', () => {panel.reset(); panel.focusInput()})
document.querySelector('#language')!.addEventListener('change', event => {panel.cancel(); locale = (event.target as HTMLSelectElement).value as Locale})
for (const button of document.querySelectorAll<HTMLButtonElement>('[data-question]')) button.addEventListener('click', () => void panel.ask(button.dataset.question!))
window.addEventListener('pagehide', () => panel.cancel())
