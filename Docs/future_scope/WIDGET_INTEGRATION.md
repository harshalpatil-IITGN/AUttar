# Future integration of the AUttar widget with AU Bank

**Status: Proposed — 20 December 2026.** The current widget demo is a functional prototype and uses a Web Component. An AU-approved production embeddable release and validation on the official site are future work.

## Goal and placement

Add a small “Ask AUttar” launcher on approved public AU pages. Customers can ask about products or services while remaining on the page, open verified source links and optionally continue in the full-page assistant. Start on savings and deposits pages where the existing prototype has the most evaluation coverage. Extend to other pages after pilot review.

The widget uses `<auttar-assistant>` and Shadow DOM, with a lazy-loaded chat panel. It shares verified answer rendering with the full-page frontend. Existing configurable attributes include `data-api-base` and `data-locale`. The present Vite build is a demo application; establish a stable, independently embeddable entry point before promising a production snippet or package.

## Recommended architecture

```mermaid
flowchart LR
    PAGE[Public AU product page] --> LOADER[Versioned widget loader]
    LOADER --> PANEL[Lazy-loaded Shadow DOM panel]
    PANEL -->|HTTPS API through AU origin| GW[AU gateway]
    GW --> API[Shared AUttar FastAPI]
    API --> RAG[Retrieval and verified answers]
    RAG --> PANEL
    PANEL -->|Official source or full-page link| PAGE
```

## Integration steps

1. **Agree scope and experience.** Confirm which public pages display the launcher, its position, colors, logo, accessible name, responsive behavior and dismissal. Coordinate with existing support/accessibility controls, cookie notices and page navigation. Agree whether a full-page handoff is needed. Initially keep the widget off account and transaction routes.
2. **Create a production library entry.** Extract a dedicated entry from `widget/src/auttar-assistant.ts` that registers the custom element without demo control wiring, fixture options or demo page markup. Keep the panel lazy-loaded. Use a versioned distribution directory with its entry module, dependent chunks and required brand assets. Ensure the asset URLs resolve under AU's hosting prefix, including the images used by the loading indicator.
3. **Define a supported configuration surface.** Keep locale and API origin settings consistent with the shared contract. Propose optional theme/placement attributes only when needed and validate their values. Do not accept account identifiers, bank authentication tokens or secrets in HTML attributes. Use a unique element name and protect against duplicate registration or multiple mounts.
4. **Publish artifacts on approved infrastructure.** Use a bank-managed static asset host or same-origin static route. Publish the full artifact before enabling its entry script. Pin the approved version and roll back by changing the entry URL/feature switch. Apply integrity and release provenance checks suitable for dynamic module imports. Avoid exposing developer source maps and environment-specific credentials.
5. **Connect the shared API.** Prefer a same-origin gateway as outlined in the [full-page integration](FRONTEND_INTEGRATION.md). Preserve `POST /v1/chat` and the verified SSE lifecycle. Route the required speech/configuration endpoints if audio is enabled. The existing transport expects an origin-style API base; any path-prefix changes must be tested across chat, speech and history clients.
6. **Integrate the component.** Provide the bank's website team with an approved snippet, configuration reference, version compatibility matrix and rollback directions. Place the component on the selected staging pages. Load only one copy.
7. **Review CSP and permissions.** Approve exact script, style, image and connect destinations under the bank's policies. The component creates styles inside its Shadow DOM; review CSP-compatible style delivery rather than simply allowing inline styles globally. If serving JS cross-origin, configure the required module CORS behavior and ensure dynamically imported chunks load. Voice needs HTTPS, explicit microphone permission and the host's compatible Permissions Policy. Retain typed input when permission is denied.
8. **Decide session and history behavior.** The current widget has in-memory conversation UI and does not create the full-page history sessions by itself. Start with temporary chat sessions or an explicit link to the full-page assistant. Adding shared persistence later requires an approved history API integration and browser ownership check. A first-party same-origin deployment can share the guest identifier deliberately. Cross-origin or iframe designs may have restrictive cookie behavior; do not presume browser cookies are shared.
9. **Run integration tests.** Test on real AU staging page templates, including existing floating controls, navigation between pages, a hostile page stylesheet, keyboard/focus, screen readers, scrolling, 320px layouts, slow networks, module load errors and cancellation. Test all answer paths and invalid/unverified stream events. Verify every link stays within the approved AU source scope.
10. **Measure and release.** Compare page-load performance before and after embedding, bytes transferred before launcher use, opening latency, error rate and cost of chatbot requests. Enable on a small pilot traffic segment. Monitor and tune, then widen placement after acceptance. Remove or switch off the launcher if a release causes errors.

## Proposed integration snippet

Illustrative only — the filenames and host route are planned release outputs, not files present in the current demo build.

```html
<auttar-assistant data-locale="en"></auttar-assistant>
<script
  type="module"
  src="/assets/auttar/v1.0.0/auttar-assistant.js">
</script>
```

With the same-origin API arrangement, the element uses the current origin by default. The AU web team should pin an actual approved artifact version and configure the route to the API; the snippet is not a live site modification.

## Local build checks and release gate

```powershell
npm.cmd --prefix widget ci
npm.cmd --prefix widget test
npm.cmd --prefix widget run typecheck
npm.cmd --prefix widget run build -- --base /widget/
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check.ps1
```

The current commands build and test the demo. Add a standalone embed build and integration test once that package is implemented. Acceptance requires a real staging page loading the approved snippet, functioning citations, a verified answer before display, safe fallback, no interference with the host UI and a measured page performance budget. Voice and history must be tested separately if enabled.

## References

- [Existing widget guide](../../widget/README.md), [widget loader](../../widget/src/auttar-assistant.ts), [Vite configuration](../../widget/vite.config.ts), [integration audit](../project_audit/INTEGRATION.md).
- [MDN CSP connect-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/connect-src).
- [User identity and chat history](USER_IDENTITY_AND_CHAT_HISTORY.md).
