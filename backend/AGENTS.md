# Backend lane
- FastAPI, Python 3.11+. Providers (LLM, embeddings, vector store, storage, speech, cache) sit behind interfaces in `app/adapters/`; the active provider is chosen by `AUTTAR_MODE`.
- The verifier (`app/verify/`) is deterministic code with unit tests: number lock (lakh/crore, Devanagari digits, wrong-product case), citation check, advice/transaction filter. Never replace it with an LLM call.
- PII masking happens before any LLM call, log or cache write. Tests must prove raw PII never reaches logs.
- Answers use the structured JSON contract in `contracts/`. Do not stream unverified model tokens.
- Chunk IDs are deterministic: sha1(canonical_url)#n.
