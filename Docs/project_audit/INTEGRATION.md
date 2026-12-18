# 4. Integration requirement

Audit against the official AI Discovery brief, 18 December 2026.

| Requirement | Status | Evidence and remaining work |
| --- | --- | --- |
| Lightweight SDK or npm package | Partial | TypeScript web component and build exist. A public versioned npm distribution is pending. |
| Embeddable widget | Built | Shadow DOM component and [live widget demo](https://13.127.175.156/widget/). The host can keep its own page layout. |
| Small snippet | Built | [Widget integration guide](../../widget/README.md) documents module script and component tag. Validate a standalone production embed on an approved AU test origin. |
| Branding, placement and behavior | Partial | AU-inspired branding and configurable API origin and locale. Public theme/placement options and bank approval remain. |
| Secure documented APIs | Partial | HTTPS, verification before display, OpenAPI and SSE contracts. Check actual deployment against schema and approved cross-origin integration, authentication and security review. |
| Desktop and mobile | Partial | Responsive layouts, keyboard and ARIA status; previous desktop/mobile synthetic checks. Real-device and assistive-technology tests remain. |
| Versioning and rollback | Partial | v1 routes, versioned corpus and documented release backup. Exercise deployed rollback and versioned widget releases. |
| Minimal website performance impact | Partial | Lazy-loaded panel and small loader. Measure Core Web Vitals and asset impact on an approved host site. |
| Controlled configuration/content updates | Partial | Operator-controlled env, approved crawl/publish and release workflow. Automatic refresh and admin controls remain. |

Integration should first be tested on an AU-approved staging host, including CSP, CORS/same-origin proxy, HTTPS microphone permissions and API throttling. The current public demo serves both surfaces through one origin.
