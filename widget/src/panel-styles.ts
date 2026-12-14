// Panel styles. They load with chat-panel.ts, not with the loader, so pages
// that never open the assistant never download them. Colours use the custom
// properties set on :host in loader-styles.ts.

export const PANEL_STYLES = `
.panel {
  position: fixed;
  right: 16px;
  bottom: 80px;
  z-index: 2147483000;
  width: min(400px, calc(100vw - 32px));
  max-height: min(640px, calc(100vh - 112px));
  display: flex;
  flex-direction: column;
  background: #ffffff;
  border: 1px solid #c4c4c4;
  border-radius: 12px;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.25);
  overflow: hidden;
}
.panel header {
  display: flex;
  align-items: flex-start;
  gap: 0.5rem;
  padding: 0.75rem 1rem;
  background: var(--auttar-accent);
  color: #ffffff;
}
.panel header div { flex: 1; }
.panel h2 { margin: 0; font-size: 1.125rem; }
.panel header p { margin: 0.125rem 0 0; font-size: 0.875rem; }
.panel header button { background: transparent; border-color: #ffffff; padding: 0.25rem 0.75rem; min-height: 36px; }
.panel header button:hover { background: rgba(255, 255, 255, 0.15); }
.panel header button:focus-visible { outline-color: #ffd27a; }

.body { flex: 1; overflow-y: auto; padding: 1rem; display: grid; gap: 0.75rem; align-content: start; }
.status { margin: 0; color: var(--auttar-muted); font-size: 0.9375rem; min-height: 1.5em; }
.status[data-busy="true"]::before {
  content: "";
  display: inline-block;
  width: 0.75em;
  height: 0.75em;
  margin-right: 0.5em;
  border: 2px solid var(--auttar-accent);
  border-right-color: transparent;
  border-radius: 50%;
  animation: auttar-spin 0.8s linear infinite;
  vertical-align: -0.1em;
}
@media (prefers-reduced-motion: reduce) { .status[data-busy="true"]::before { animation: none; } }
@keyframes auttar-spin { to { transform: rotate(360deg); } }

.result:empty { display: none; }
.result { display: grid; gap: 0.75rem; }
.asked { margin: 0; font-weight: 600; }
.tag {
  justify-self: start;
  font-size: 0.75rem;
  border: 1px solid var(--auttar-muted);
  color: var(--auttar-muted);
  border-radius: 4px;
  padding: 0 0.375rem;
}
.notice { margin: 0; padding: 0.75rem; border-left: 4px solid var(--auttar-focus); background: #fff4eb; }
.claims { margin: 0; padding: 0; list-style: none; display: grid; gap: 0.75rem; }
.claims li { padding: 0.75rem; background: #f3f7f8; border-radius: 8px; }
.claims p { margin: 0; }
.cite { margin-top: 0.375rem !important; font-size: 0.875rem; color: var(--auttar-muted); }
.cite a { color: var(--auttar-accent); font-weight: 600; text-decoration: underline; }
.cite a:hover { color: var(--auttar-accent-dark); }
.followups h3 { margin: 0 0 0.375rem; font-size: 0.9375rem; }
.followups ul { margin: 0; padding: 0; list-style: none; display: grid; gap: 0.375rem; }
.followups button { text-align: left; width: 100%; }

form { border-top: 1px solid #dcdcdc; padding: 0.75rem 1rem 1rem; display: grid; gap: 0.375rem; }
label { font-weight: 600; }
input {
  width: 100%;
  padding: 0.5rem 0.75rem;
  border: 2px solid #6b6b6b;
  border-radius: 8px;
  min-height: 44px;
  color: #1a1a1a;
  background: #ffffff;
}
.hint { margin: 0; font-size: 0.8125rem; color: var(--auttar-muted); }
.actions { display: flex; gap: 0.5rem; flex-wrap: wrap; }
`
