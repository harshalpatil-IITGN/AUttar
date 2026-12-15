// Styles live inside the Shadow DOM, so the host page's CSS selectors cannot
// reach them and ours cannot leak out. `all: initial` on :host also stops
// inherited properties (font, colour, line-height) from flowing in.
// This file holds only what the launcher needs; panel-styles.ts loads with
// the panel. Colour pairs below meet WCAG 2.1 AA contrast (4.5:1 for text, 3:1 for UI).

export const LOADER_STYLES = `
:host {
  all: initial;
  display: block;
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans", "Noto Sans Devanagari", sans-serif;
  font-size: 16px;
  line-height: 1.5;
  color: #1a1a1a;
  --auttar-accent: #59285f;
  --auttar-accent-dark: #3d1942;
  --auttar-focus: #b74713;
  --auttar-orange: #ed6c25;
  --auttar-muted: #625968;
}
*, *::before, *::after { box-sizing: border-box; }
[hidden] { display: none !important; }

button, input { font: inherit; }
button {
  cursor: pointer;
  border-radius: 8px;
  border: 2px solid var(--auttar-accent);
  padding: 0.5rem 1rem;
  background: var(--auttar-accent);
  color: #ffffff;
  min-height: 44px;
}
button:hover { background: var(--auttar-accent-dark); border-color: var(--auttar-accent-dark); }
button.secondary { background: #ffffff; color: var(--auttar-accent); }
button.secondary:hover { background: #f4edf6; }
button:disabled { cursor: not-allowed; opacity: 0.6; }
:focus-visible { outline: 3px solid var(--auttar-focus); outline-offset: 2px; }

.launcher {
  position: fixed;
  right: 16px;
  bottom: 16px;
  z-index: 2147483000;
  border-radius: 999px;
  padding: 0.75rem 1.25rem;
  font-weight: 600;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.25);
}

`
