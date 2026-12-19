// Panel styles. They load with chat-panel.ts, not with the loader, so pages
// that never open the assistant never download them. Colours use the custom
// properties set on :host in loader-styles.ts.

export const PANEL_STYLES = `
.panel {
  font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
  position: fixed;
  right: 16px;
  bottom: 80px;
  z-index: 2147483000;
  width: min(420px, calc(100vw - 32px));
  max-height: min(640px, calc(100vh - 112px));
  display: flex;
  flex-direction: column;
  background: #ffffff;
  border: 1px solid #ded1e1;
  border-radius: 18px;
  box-shadow: 0 12px 40px rgba(61, 25, 66, 0.22);
  overflow: hidden;
}
.panel header {
  display: flex;
  align-items: flex-start;
  gap: 0.5rem;
  padding: 0.75rem 1rem;
  background: var(--auttar-accent);
  border-top: 4px solid var(--auttar-orange);
  color: #ffffff;
}
.panel header div { flex: 1; }
.brand-logo { width: 220px; height: 82px; max-width:100%; object-fit: contain; border-radius:8px; }
.voice {touch-action:manipulation;user-select:none;}
.voice[aria-pressed="true"] {background:#ed6c25;color:white;}
.panel h2 { margin: 0; font-size: 1.125rem; }
.panel header p { margin: 0.125rem 0 0; font-size: 0.875rem; }
.panel header button { background: transparent; border-color: #ffffff; padding: 0.25rem 0.75rem; min-height: 36px; }
.panel header button:hover { background: rgba(255, 255, 255, 0.15); }
.panel header button:focus-visible { outline-color: #ffd27a; }

.body { flex: 1; overflow-y: auto; padding: 1rem; display: grid; gap: 0.75rem; align-content: start; background: #faf7fb; }
.status { margin: 0; padding: 0.25rem 0; color: var(--auttar-muted); font-size: 0.875rem; }
.status:empty { display: none; }
.status[data-busy="true"]::before {
  content: "";
  display: inline-block;
  width: 1.5em;
  height: 1.5em;
  margin-right: 0.5em;
  border: 2px solid var(--auttar-accent);
  border-right-color: transparent;
  border-radius: 50%;
  background: url('/brand/favicon.svg') center / 65% no-repeat;
  animation: auttar-spin 0.8s linear infinite;
  vertical-align: -0.1em;
}
@media (prefers-reduced-motion: reduce) { .status[data-busy="true"]::before { animation: none; } }
@keyframes auttar-spin { to { transform: rotate(360deg); } }

.result:empty { display: none; }
.result { display: grid; gap: 0.75rem; }
.turn { display: flex; flex-direction: column; gap: 0.75rem; }
.message { max-width: 90%; overflow-wrap: anywhere; padding: 0.75rem 0.875rem; }
.message p { margin: 0; }
.user-message { align-self: flex-end; color: #ffffff; background: var(--auttar-accent); border-radius: 14px 14px 3px 14px; }
.assistant-message { align-self: flex-start; background: #ffffff; color: #291d2e; border: 1px solid #e7ddec; border-radius: 14px 14px 14px 3px; }
.tag {
  justify-self: start;
  font-size: 0.75rem;
  border: 1px solid var(--auttar-muted);
  color: var(--auttar-muted);
  border-radius: 4px;
  padding: 0 0.375rem;
}
.notice { margin: 0; border-left: 3px solid var(--auttar-orange); padding-left: 0.625rem; }
.claims { margin: 0; padding: 0; list-style: none; display: grid; gap: 0.875rem; line-height: 1.55; }
.claims.steps { list-style: decimal; padding-inline-start: 1.5rem; }
.claims li { padding: 0; }
.claims p { margin: 0; }
.answer-part { display:grid; gap:.35rem; margin:0 0 .75rem; }
.answer-part h3 { margin:0; font-size:.95rem; color:var(--auttar-accent); }
.cite { margin-top: 0.375rem !important; font-size: 0.875rem; color: var(--auttar-muted); }
.cite a { color: var(--auttar-accent); font-weight: 600; text-decoration: underline; }
.cite a:hover { color: var(--auttar-accent-dark); }
.cite a.support-link { display: inline-block; padding: 0.5rem 0.75rem; margin-top: 0.375rem; border: 1px solid var(--auttar-accent); border-radius: 8px; }
.source-loading { display:grid; place-items:center; position:absolute; inset:0; background:#ffffffed; z-index:2; pointer-events:none; }
.source-loading::before { content:''; width:72px; height:72px; border-radius:50%; background: url('/brand/favicon.svg') center / 45px no-repeat; grid-area:1/1; }
.source-loading::after { content:''; grid-area:1/1; width:84px; height:84px; border-radius:50%; border:4px solid #e7ddec; border-top-color:var(--auttar-orange); animation:auttar-spin .75s linear infinite; }
@media (prefers-reduced-motion: reduce) { .source-loading::after { animation:none; } }
.followups h3 { margin: 0 0 0.375rem; font-size: 0.9375rem; }
.followups ul { margin: 0; padding: 0; list-style: none; display: grid; gap: 0.375rem; }
.followups button { text-align: left; width: 100%; }

form { border-top: 1px solid #e7ddec; padding: 0.65rem 1rem 0.8rem; display: grid; gap: 0.35rem; }
label { font-weight: 600; }
.composer { display:flex; align-items:center; gap:4px; border:2px solid #8a748e; border-radius:12px; background:#fff; padding:3px; min-width:0; }
.composer:focus-within { border-color:var(--auttar-accent); }
input {
  flex:1; min-width:0; width:100%;
  padding: 0.5rem 0.75rem;
  border: 0;
  border-radius: 8px;
  min-height: 44px;
  color: #1a1a1a;
  background: #ffffff;
}
.composer input:focus-visible { outline:none; }
.composer .icon-button { flex:none; min-height:40px; min-width:40px; padding:6px; display:inline-flex; align-items:center; justify-content:center; gap:4px; border-radius:9px; }
.composer .voice { border-color:transparent; }
.composer .voice-label { font-size:0.73rem; white-space:nowrap; }
.hint { margin: 0; font-size: 0.8125rem; color: var(--auttar-muted); }
`
