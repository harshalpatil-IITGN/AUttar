# 5. Minimum functional expectations

Audit against the official AI Discovery brief, 18 December 2026.

| Requirement | Status | Evidence and remaining work |
| --- | --- | --- |
| Natural-language answers from approved AU content | Built, quality partial | Published corpus and live public answers. Organic, compound and coverage-gap questions still need broader evaluation. |
| Relevant citations | Built, accuracy pending | Verified source IDs resolve against pinned passages. Shared UI deduplicates links per page/PDF while retaining claim references. Human citation assessment remains. |
| Conversational follow-ups | Built, scope limited | Full-page owned session context, four recent turns within 30 minutes. Previous live car-loan follow-up succeeded. More contextual tests and popup context evaluation remain. |
| Clear inability to answer | Built | CANNOT_FIND and partial response notice. Measure false refusals and missed escalations. |
| Avoid invented products, rates, charges, policies or commitments | Partial | Evidence/number checks and review before reveal. Measure unsupported claims across representative real answers. |
| Direct to appropriate official page or support | Partial | Cited page links and hand-off path; coverage and real escalation tests remain. |
| Protect against injection and misuse | Partial | Masking, untrusted retrieval content, refusal, verification and fixture tests. Structured independent attack assessment remains. |
| Multiple simultaneous users | Demonstrated at small scale | Three concurrent public HTTP requests completed. Sustained load and distinct browser isolation tests remain. |
| Practical integration | Built | Live popup and full-page applications, shared verified API and integration docs. Bank host-site acceptance pending. |
| Measurable evidence | Partial | Measured live latency and completion, test counts, 50-question evaluation sheet. Independent quality and human-rating results pending. |

See the [evaluation report](../../eval/RESULTS_2026-12-18.md) for actual findings and the [integration audit](INTEGRATION.md) for remaining integration checks.
