# AUttar: project context (ground truth)

## Challenge
AUreka 2026, UC1 "AI Discovery: AI-Powered Conversational Search Assistant" for AU Small Finance Bank. The website has 3,000+ pages. Customers can't find answers. Build an assistant that answers natural-language questions using only approved website content, with citations, embeddable via script snippet or npm package, safe for a regulated bank, and scalable.

Timeline: Phase 4 build and submission 11-20 Dec 2026. Virtual presentation 22 Dec. Grand finale Jaipur 28-30 Dec (finalists): live testing, prototype demo, jury pitch, Q&A. Hidden and adversarial questions are possible.

## Requirements (from the official brief)
- T1 Content: sitemap-driven crawl of authorised public URLs; handle redirects, duplicates, exclusions; re-crawl at least every 24h; detect stale and conflicting content; admin backend for on-demand refresh and crawl status, failures, last success.
- T2 Answer engine: pick relevant content (including multi-page questions); grounded answers with citations; follow-up context; say when it can't reliably find an answer; route secure-channel and human-help requests to official pages/channels; never invent products, rates, charges, policies.
- T3 Languages and voice: English, Hindi, Hinglish (typos, mixed queries); voice input required, voice output optional; quality measured per language.
- T4 Security: layered protection against prompt injection, jailbreaks, leakage, abuse; documented limits; never collect credentials/account numbers/PINs/OTPs/CVVs; separate information from advice; never claim transactions.
- T5 Interface: accessible, mobile-responsive, suggested questions, guided journeys, source links; embeddable widget (script tag or npm); configurable; minimal performance impact; documented, versioned APIs with rollback.
- T6 (good to have): scalable cloud deployment, caching, rate limiting, queues, retries, monitoring, cost per interaction, dev/test/prod, HA/DR.
- Evaluation: reproducible benchmark (simple, complex, ambiguous, multi-turn, comparison/eligibility, multi-page, typos, out-of-scope, adversarial). Report correctness, citation accuracy, retrieval relevance, completeness, unsupported-claim rate, refusal/escalation accuracy, latency, per-language results, human evaluation.

## Our design (see AUttar_v2 deck)
- Five paths decided before any answer: ANSWER, GUIDE, CLARIFY, HAND_OFF, CANNOT_FIND (includes out-of-scope such as forecasts). One enum used everywhere. CLARIFY shows all matching options with criteria; no ranking, no "best for you".
- Pipeline: input guard (PII mask, injection flags) -> router + query rewrite (resolve follow-ups; normalise Hinglish and typos to an English retrieval query) -> hybrid retrieval (BM25 + multilingual vectors, metadata filters) + rerank -> answer model returns structured JSON {path, language, claims[{text, source_ids[]}], followups[], handoff_channel?, confidence} -> verifier -> reveal.
- Do NOT stream raw model tokens. Verification runs before display: stream status events, then reveal the verified answer.
- Number lock: every rate, fee, amount, date and percentage must appear in the cited passage after normalisation (Rs/INR/rupee symbol, lakh/crore, Indian digit grouping, Devanagari digits, 7% vs 7.00%, ranges) and must belong to the cited product/attribute. Deterministic code, not an LLM. Failure removes the claim or blocks the answer.
- Confidence gate: weak retrieval or failed verification -> CANNOT_FIND with the closest page and care channel. Thresholds calibrated on the dev benchmark.
- Banking terms: explained only from AU glossary/FAQ pages; otherwise "not on AU's website".
- Ingestion: sitemap minus exclusions; PDFs found via page links; conditional GET; canonical URLs; JS rendering only where needed; hash of cleaned main content; near-duplicate check; heading-based chunking (tables whole); deterministic chunk IDs sha1(canonical_url)#n; metadata {url, title, section_anchor, product, page_type, tier, lang, content_hash, effective_date, crawled_at}; tombstones; versioned index snapshots with rollback.
- Conflict radar: extract structured facts (product x attribute x value x unit x effective_date) from tables, starting with savings rates and charges; mismatches go to admin review; answers cite the admin-designated authoritative page.
- Tiers: Tier 1 official product/fee pages, Tier 2 FAQ/support, Tier 3 everything else; retrieval prefers Tier 1 and falls back downward.
- Languages: core en, hi (Devanagari), hinglish (Roman Hindi). Extra: Marathi first; others configured, not benchmarked. Reply in the user's language; figures, product names and links stay exactly as on the AU page.
- Security layers: edge (rate limits, size caps, CORS allowlist), input (credential/PII masking before any model call or log), design (no account data; page text is data), output (verifier), watch (masked audit log; red-team suite in CI). Never claim jailbreak-proof; keep a limitations doc.
- Data: session context in cache with TTL (default 30 min); masked chat logs with expiry (default 90 days); voice transcribed then discarded; admin log reads are logged.
- Model registry: roles router, answer, embeddings, speech; config-versioned with rollback. Canary and two-person approval are Planned, not Built.

## Stack and cost constraints
- Backend Python/FastAPI. Widget: TypeScript web component `<auttar-assistant>` (Shadow DOM, small lazy-loaded loader). Admin console: reuse the better of frontend/frontend-next.
- AUTTAR_MODE=local: Ollama + multilingual embeddings (bge-m3 or multilingual-e5) + Chroma/FAISS + SQLite. Everyone must be able to run this with no AWS.
- AUTTAR_MODE=aws: Bedrock (only models enabled in the sandbox; ChatGPT API is also provided), DynamoDB on-demand, S3, CloudFront, Polly, Transcribe (confirm streaming per language), Secrets Manager.
- The organiser provides one AWS account with a shared USD 100 budget for the whole team. Use Mumbai (ap-south-1). Avoid hourly-billed services (OpenSearch domains, RDS/Aurora, NAT gateways, SageMaker). Default vector index: FAISS/hnswlib + BM25 saved as a versioned snapshot in S3 and loaded by the API. One small API container; scale only for the load test.
- Legacy Pinecone/Supabase/Gemini adapters: keep only if cleanly isolated, behind flags, off by default.

## Prototype scope
Fully benchmarked: deposits and savings (savings accounts, fixed deposits). Crawler and admin cover the wider sitemap as far as budget allows. Out of scope: login, transactions, account data, telephony, training models.

## Daily gates (12-19 Dec; 20 Dec submission)
1 contracts frozen + mock API · 2 right chunks on fixtures · 3 cited answer on real pages · 4 number lock + PII masking tested · 5 public URL on AWS · 6 red-team triaged · 7 feature freeze 18 Dec 18:00 + measured numbers · 8 submission package ready.
