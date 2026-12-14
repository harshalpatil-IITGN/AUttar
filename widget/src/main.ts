// Demo entry point. It loads the widget and wires the demo's fixture controls
// to the element's data-* attributes. A real host page would only need the
// <auttar-assistant> tag and the widget script.

import './auttar-assistant'

const assistant = document.querySelector('auttar-assistant')!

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
