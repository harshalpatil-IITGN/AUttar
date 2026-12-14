// Demo entry point. It loads the widget and wires the demo's fixture controls
// to the element's data-* attributes. A real host page would only need the
// <auttar-assistant> tag and the widget script.

import './auttar-assistant'

declare const __AUTTAR_USE_LOCAL_API__: boolean

const assistant = document.querySelector('auttar-assistant')!

if (__AUTTAR_USE_LOCAL_API__) {
  assistant.removeAttribute('data-mock-path')
  document.querySelector<HTMLElement>('#fixture-controls')!.hidden = true
  document.querySelector<HTMLElement>('#locale-controls')!.hidden = true
  document.title = 'AUttar local citation demo'
  document.querySelector('#demo-description')!.textContent =
    'This demo uses the local AU snapshot. Try “What does AU say about RuPay Classic Debit Card?”'
}

for (const radio of document.querySelectorAll<HTMLInputElement>('input[name="fixture-case"]')) {
  radio.addEventListener('change', () => {
    if (radio.checked) assistant.dataset.mockPath = radio.value
  })
}

const locale = document.querySelector<HTMLSelectElement>('#demo-locale')!
locale.addEventListener('change', () => {
  assistant.dataset.locale = locale.value
})

document.querySelector('#demo-open')!.addEventListener('click', () => void assistant.open())
