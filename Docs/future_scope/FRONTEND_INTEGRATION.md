# Future integration of the full-page AUttar frontend with AU Bank

**Status: Proposed — 20 December 2026.** The public competition prototype is running at the user-reported address `https://3.109.134.40/`. The official website integration requires AU's web, infrastructure and security teams to approve the design. All routes below are illustrative and must be agreed with the bank.

## Objective

Provide an AI-powered conversational search destination on the official AU website, for public product discovery, eligibility information and service guidance. A customer should be able to enter through the bank's search/navigation and follow cited official pages to complete the next step. The full-page frontend has its own conversation layout, Explore AU shortcuts and recent chats.

## Recommended architecture

Serve the production frontend and its public API through the same approved HTTPS website origin. An internal reverse proxy or bank-managed gateway can route the API to the AUttar service without exposing the model credentials or internal infrastructure. A dedicated AU-managed subdomain is an alternative for a standalone assistant, with its own same-origin API proxy and browser history scope.

```mermaid
flowchart TD
    SITE[Official AU website] -->|Ask AUttar link| FE[Full-page AUttar UI]
    FE -->|Same-origin HTTPS and SSE| EDGE[AU gateway / WAF]
    EDGE --> API[FastAPI]
    API --> GUARD[Input masking and routing]
    GUARD --> RET[Approved AU corpus retrieval]
    RET --> LLM[Draft and verify answer]
    LLM --> API
    API -->|Verified answer and citations| FE
    API --> DB[(Approved chat history store)]
    FE -->|Customer chooses link| SITE
```

## Integration steps

1. **Agree placement and ownership.** Add an approved entry point such as “Ask AUttar” in public navigation or site search results. Agree the route (for example, `/assistant/`), brand, disclaimer, return-to-site navigation, mobile behavior and content coverage. Keep signed-in account and transaction pages outside the initial pilot.
2. **Inventory the current interfaces.** Use `frontend/src/main.ts`, the shared `widget/src/chat-panel.ts` and the API contracts. The application currently sends requests to `/v1/chat`, `/v1/history/sessions` and speech endpoints on its own origin. Confirm the bank's route prefixes and avoid collisions with existing APIs. If a dedicated prefix is required, make all API and asset bases configurable together, including history and voice. Preserve compatibility with the existing prototype and local mode.
3. **Prepare a versioned artifact.** Build a candidate from a reviewed commit. The existing Vite output is in `frontend/dist/`; a nested website route also requires testing the Vite base path and root-relative brand assets. Run the normal local checks below. Keep frontend assets immutable per release, and publish the HTML entry point only after all hashed assets are available.
4. **Establish an AU-approved backend environment.** Deploy the service behind the bank's edge and use a private runtime endpoint. Configure authorized providers, approved knowledge sources and snapshot versions, encrypted storage, timeouts, quotas, observability and restricted administrative access. The existing EC2/Nginx/systemd deployment is a useful starting point for the demo. Production capacity, disaster recovery and provider approval require separate validation.
5. **Route the browser requests.** The bank gateway serves the UI and internally forwards only the required public APIs to FastAPI. Propagate trusted HTTPS information, preserve streaming response boundaries and disable caching/buffering for SSE and private history. Use a restrictive CORS policy if a different origin is unavoidable; the preferred same-origin arrangement avoids that dependency. Scope the application's cookie deliberately and keep it separate from banking login cookies.
6. **Review browser policies and branding.** Coordinate CSP, allowed assets/connections and microphone permission. Do not widen the bank's CSP globally for AUttar. Verify responsive layouts, keyboard navigation, screen reader announcements and official-source link destinations.
7. **Validate the approved corpus.** Obtain crawl authorization, agreed URL scope and freshness expectations. Reuse the pinned index and citation checks. Respond with a clear handoff if information is absent, stale or private. Use the existing no-transaction and credential protections.
8. **Test on an AU-controlled staging origin.** Test anonymous users, blocked inputs, compound questions, citations, context, history isolation, unavailable upstreams, audio permission and denied permissions. Exercise request cancellation and SSE interruptions. Review error messages and verify no private responses are cached. Perform the bank's penetration test and accessibility review.
9. **Pilot and gradually enable.** Start with one public entry point and limited traffic. Track retrieval and answer quality, language performance, p50/p95 latency, service failures, cost per completed request and handoff behavior. Set limits and alerts from measured pilot volumes.
10. **Operate and roll back.** Use a feature switch or route change to restore the previous search experience. Keep the previous frontend/backend artifact and compatible corpus snapshot available. Follow an approved backup, retention and recovery policy for chat history. Re-test deployment and recovery before broad rollout.

## Build and development checks

From the repository root in PowerShell, using the appropriate reviewed development configuration:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check.ps1
npm.cmd --prefix widget ci
npm.cmd --prefix widget test
npm.cmd --prefix widget run typecheck
npm.cmd --prefix frontend run build
```

The build creates the current demo artifact. For an agreed subpath, test the adjusted API and asset base configuration before publishing. Provider secrets belong in the approved backend secret store.

## Acceptance criteria

- AU's entry point opens the assistant on an approved HTTPS origin, including mobile layouts.
- A complete answer appears only after verification; failed/interrupted streams display an appropriate retry state.
- Every banking fact has its supporting official source; sensitive/account-specific requests follow an appropriate safe response.
- Recent chats are isolated by browser or approved authenticated identity, as described in the [user history plan](USER_IDENTITY_AND_CHAT_HISTORY.md).
- Planned languages are released only when they meet the [multilingual acceptance criteria](MULTILINGUAL_INPUT_OUTPUT.md).
- Performance, accessibility, cost and security evidence is recorded on the actual staging configuration. Rollback is exercised.

## References

- [Project context](../PROJECT_CONTEXT.md), [production readiness audit](../project_audit/PRODUCTION_READINESS.md), [AWS deployment](../AWS_DEPLOYMENT.md) and [live update runbook](../LIVE_UPDATES.md).
- [OpenAPI contract](../../contracts/openapi.yaml).
- [MDN CSP connect-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/connect-src).
