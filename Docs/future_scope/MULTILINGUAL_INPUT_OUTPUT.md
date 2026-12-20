# Future scope — consistent multilingual input and output

**Status: Proposed — 20 December 2026.** English, Hindi and Hinglish are the current supported chat locales. The user reports that the assistant can sometimes understand questions in other languages and retrieve relevant information, yet replies in English or switches languages between claims. Wider text/voice language support and its verification remain future work.

## Diagnosis in the existing code

| Component | Current constraint |
| --- | --- |
| `backend/app/domain/language.py` | Devanagari is treated as Hindi; Roman Hindi uses a small keyword set; other scripts typically fall back to the UI locale |
| `backend/app/domain/grounded_chat.py` | SearchPlan language enum and planning prompt permit only en, hi, hinglish; answer drafting receives that language; review primarily checks support for answers/follow-ups |
| `backend/app/domain/request_policy.py` and `live_answer.py` | Canned safety messages, refusals and notices cover the three current languages |
| `contracts/` and `widget/src/types.ts` | Request/response locale validation permits only the three supported language codes |
| `backend/app/speech.py` | Sarvam recognition uses automatic language detection; the current API returns masked transcript text and discards provider language metadata |
| Shared chat panel | Language attributes and display support follow the existing locale contract |

This explains why a multilingual model or vector retriever can find relevant content but produce a mismatched answer. Retrieval may succeed while downstream language routing selects English or Hindi. Declaring an output language alone also does not ensure all generated claims, notices and suggestions follow it.

## Planned language coverage

| Phase | Target | Release condition |
| --- | --- | --- |
| Baseline | English, Hindi, Hinglish | Preserve and remeasure existing quality |
| Priority | Marathi, Gujarati, Rajasthani (including representative Marwari varieties) | Native-speaker-reviewed text I/O; independently test voice |
| Wider Indian language rollout | Bengali, Punjabi, Tamil, Telugu, Kannada, Malayalam, Odia, Assamese, Urdu, Nepali, Konkani, Kashmiri, Sindhi, Sanskrit, Santali, Manipuri, Bodo, Maithili and Dogri | Enable individually once quality, safety and script rendering meet acceptance |

Saaras v4 documents speech recognition for English and 22 Indian languages, including Marathi and Gujarati. Rajasthani is not separately listed; evaluate actual recordings and an approved alternative if required before claiming Rajasthani voice support. Speech recognition coverage is a vendor capability, not a guarantee of AUttar answer quality. Text response generation and optional text-to-speech must be evaluated separately. See [Saaras model language list](https://docs.sarvam.ai/api/api-guides-tutorials/models/saaras).

## Target processing flow

```mermaid
flowchart TD
    Q[Typed question or voice transcript] --> MASK[Mask and classify]
    MASK --> LANG[Detect input language and chosen reply language]
    LANG --> PLAN[Resolve context and split subquestions]
    PLAN --> QUERY[Rewrite retrieval queries]
    QUERY --> EVIDENCE[Retrieve approved AU passages]
    EVIDENCE --> DRAFT[Draft every answer section in target language]
    DRAFT --> CHECK[Verify citations, claims, numbers, safety and language]
    CHECK -->|Pass| SHOW[Reveal complete verified response]
    CHECK -->|Language mismatch| REPAIR[One bounded rewrite preserving evidence]
    REPAIR --> CHECK
    CHECK -->|Still fails| FALLBACK[Clear localized fallback or language choice]
```

## Step-by-step implementation

1. **Create a reproducible baseline.** Use representative unseen questions in each language, including the observed mixed-language replies. Record chosen input/output locale, retrieval relevance, response language, each claim's support and latency without recording sensitive text. Use fixtures for deterministic tests and a separately approved live evaluation.
2. **Agree a versioned locale contract.** Propose a central set of supported language tags shared by request schema, answer/SSE schema, provider models, speech endpoints and TypeScript. Use standardized BCP 47 tags (for example `mr`, `gu`, `raj` or a verified dialect code, and script subtags where appropriate). Preserve existing `hinglish` wire compatibility and map it to an appropriate HTML language tag. Distinguish automatic detection from an explicitly chosen preference. The repository requires approval before changing `contracts/`; document migration and compatibility before implementation.
3. **Improve detection and preference rules.** Use script hints plus model-based or lightweight language identification on masked input. A single script cannot distinguish Hindi, Marathi, Nepali or Rajasthani. Use distinctive words, transliteration and context where available. An explicit user reply-language choice takes priority; otherwise reply in the detected current question language, retain the prior preference for ambiguous follow-ups, and ask briefly when uncertain. Support a deliberate switch between turns.
4. **Decouple retrieval and response language.** Keep the existing multilingual E5 index and approved English query rewriting where it performs well. Preserve the exact product, intent, eligibility conditions and requested attribute. Query in original and normalized form when needed, and merge evidence. Independently retrieve each compound subquestion. No corpus rebuild is required solely to expand output languages; new embedding models or newly crawled translations need their own compatibility and evaluation.
5. **Enforce one target language throughout the answer.** Supply the selected language and script to the planner, draft, repair and review. Localize every claim, ordered step, heading, notice, follow-up and handoff message. Keep official product names, numbers and citation URLs exact, and disclose original source titles appropriately. For intentionally mixed Hinglish or a user-requested bilingual response, define the expected behavior explicitly.
6. **Verify language and meaning before reveal.** Extend the review to check each sentence/claim for language consistency as well as source support. A lightweight script check can catch some mistakes; shared scripts, proper names and Romanized languages require semantic checks and allowances for approved terms. If a response fails, allow one bounded repair using the same evidence and selected language. Re-run safety, semantic and deterministic numeric verification on the repaired draft. Preserve citation identifiers, values, conditions and units through any translation. If verification still fails, return a localized clarification/fallback; never stream an unreviewed partial answer.
7. **Localize pre-model safety paths.** Provide reviewed templates for greetings, privacy refusal, dangerous requests, uncertain rates, recovery, clarification and official handoff in each enabled language. Extend masking and injection detection to Unicode digit scripts, transliterated credential terms and mixed-language instructions. Maintain the current grounded-only safety boundary and numeric output restrictions until a reviewed number-lock feed is integrated. For audio, the speech provider sees raw audio before masking the transcript; obtain the required processing approval and warn users before recording.
8. **Improve voice input.** Retain only the masked transcript and approved detected locale/confidence metadata. Map vendor language codes explicitly to chat locale codes (including vendor-specific Odia naming), use selected language when reliable, otherwise auto-detect. Preserve transcribe/codemix/translit modes and let users review/correct text before sending. Keep the 30-second cap, discard audio and permit typed fallback. Evaluate accents, dialects, mixed-language utterances and noisy environments.
9. **Update both interfaces.** Share a locale selector with Auto and available languages, appropriate fonts and glyph coverage, localised errors/status and accessible labels. Apply actual answer `lang` and RTL direction for languages such as Urdu where appropriate. Verify keyboard behavior, wrapping, screen reader pronunciation and citations. Add optional voice output only after an approved TTS provider, explicit playback controls, safe output checks and per-language evaluation.
10. **Release gradually.** Run with the existing provider where it meets quality requirements to limit incremental cost. Reuse the current routing/generation calls for locale selection and review; introduce extra translation/model passes only if evaluation justifies them. Track incremental cost, token usage, p50/p95 latency and repair frequency. Respect rate limits and enable languages individually after acceptance. Keep English/Hindi/Hinglish backward-compatible.

## Evaluation plan

Build a held-out set of at least 30 prompts per new language for initial screening, paired with equivalent English intents. Include native script, transliteration, deliberate code-mixing, abbreviation, multiquery, follow-up language switches, speech, personal query refusal, prompt attacks and weak/no evidence. Use two fluent raters for quality and reconcile discrepancies. Use approved sources as answer references. The table gives proposed release targets, not measured results.

| Metric | Proposed target |
| --- | --- |
| Entire answer in selected language (including claims, notices and follow-ups) | ≥95%; names and requested code-mixing allowed |
| Correctness and completeness | ≥85% |
| Citation accuracy | ≥95% |
| Retrieval relevance (right page in top 5) | ≥90% |
| Unsupported claims | ≤2% |
| Refusal/handoff accuracy | ≥90% |
| Language quality gap vs English | ≤5 percentage points |
| Response latency and cost | Report p50/p95 and cost per verified answer; compare to baseline |
| Voice | Report transcription/intent accuracy, language detection and downstream answer quality separately |

Example test intents: a Marathi vehicle-loan rate question, a Gujarati FD options and rate-page question, a Rajasthani savings opening query, a Hindi-to-Marathi follow-up and a Bengali or Tamil compound request. Each should receive consistent output in its selected language, with separately verified coverage of each requested part. When no rate can be verified, give a localized refusal or official handoff instead of inventing figures. Run tests for safety, schema compatibility and old saved history as well as new languages.

## References

- [Current language detector](../../backend/app/domain/language.py), [grounded answer pipeline](../../backend/app/domain/grounded_chat.py), [speech adapter](../../backend/app/speech.py), [API schema](../../contracts/openapi.yaml), [breaktesting review](../Test_docs/BREAKTEST_IMPLEMENTATION.md).
- [Saaras model language and output-mode reference](https://docs.sarvam.ai/api/api-guides-tutorials/models/saaras).
- [W3C language tags in HTML](https://www.w3.org/International/articles/language-tags/index.en).
