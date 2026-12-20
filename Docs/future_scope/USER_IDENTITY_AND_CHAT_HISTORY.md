# Future scope — AU Bank users and safe chat history

**Status: Proposed — 20 December 2026.** User management, anonymous history recovery and bank authentication are deferred. The current project remains a public banking information assistant.

## Existing behavior

The full-page application stores masked questions, verified answers, citations and follow-ups in SQLite. A random 32-byte anonymous token is generated on the server and sent in the `auttar_history` cookie. Its SHA-256 hash is used as the owner ID. The cookie is HttpOnly, SameSite=Strict and Secure on HTTPS, with a 90-day maximum age. Each chat currently expires 90 days after creation. Expired records are removed on history operations. Recent context is limited to four owned turns in the last 30 minutes.

The live observations reported by the user match this design: history is available in the original browser profile but does not follow the same Gmail account to Brave, and clearing cookies/site data or switching browser profiles loses access. Clearing only cached images and files should preserve the cookie. The bank assistant does not receive the user's browser sign-in identity. Actual live storage and backup configuration must be validated separately.

## Proposed identity stages

| Stage | User identity | History behavior |
| --- | --- | --- |
| Current guest | Random browser cookie | Same origin/profile, until cookie or history expiry |
| Optional recoverable guest | Anonymous cookie plus private recovery credential | Manual restoration across browsers or after cookie loss |
| Future AU user | Verified identity from AU's approved identity system | Account-linked access across approved browsers after authentication |

The guest flow stays useful for anonymous public searches. If AU approves guest recovery, give the visitor an optional high-entropy recovery key that is displayed securely when created. A lost key cannot be reconstructed. Treat possession of the key as proof of access to that guest history, with expiry, rate limiting, rotation and revocation. Store only its hash or an appropriate keyed verifier. Do not use a typed email, device fingerprint, browser IP, or shared session ID as proof of ownership.

For actual bank users, integrate with the bank's approved identity platform and security design, with verified server-side identity and an opaque session cookie. The exact protocol and identity fields depend on AU's architecture. Login and token verification can remain in the bank's managed identity/backend layer. Avoid collecting bank login credentials in AUttar. Do not assume a browser's Gmail session is sufficient. Linking guests to an authenticated account requires explicit user choice plus proof of possession, verification of the logged-in identity, atomic migration and protection against duplicate/cross-account migration.

## Target architecture

```mermaid
flowchart TD
    B[Browser] --> G[AU gateway]
    G --> I[Guest identity or verified bank identity]
    I --> A[AUttar public information API]
    A --> M[Mask and classify input]
    M --> R[Retrieve public evidence and verify claims]
    R --> H[History service]
    H --> D[(Encrypted chat history database)]
    H --> C[Owned bounded conversation context]
    C --> A
    A --> B
```

## Data design and ownership

Reuse the current `users -> sessions -> interactions` model as the starting point. For account-linked history introduce separate records for the stable internal owner ID, verified identity mapping and revocable credentials, so cookie rotation does not change chat ownership. Define a unique mapping for the bank's approved identity issuer and stable subject. Store conversational data with owner, session, timestamps, retention and source snapshot/version metadata. Keep bank core data and the RAG corpus separate from private chat history.

All list, create, read, append, context retrieval and delete operations must derive the owner from the verified server session and scope the database operation by that owner. Validate ownership even when the client supplies a valid conversation ID. A cookie or recovery key is a bearer credential and requires protection against theft. Keep credentials out of URLs, logs, analytics and client-side storage; scope cookies to the approved host and use appropriate Secure, HttpOnly, SameSite and CSRF defenses.

## Step-by-step implementation

1. Obtain bank approval of identity flows, privacy notice, purposes, retention, access controls and data processing/provider arrangements. Decide whether anonymous history is opt-in, whether it remains on shared devices and how users can clear it.
2. Stabilize the current SQLite history database on persistent encrypted storage. Keep it outside release replacement paths. Continue using online SQLite backups and approved retention for backup copies. Restore and validate on a controlled environment; never package real conversations in public/demo artifacts.
3. Decide whether to implement recoverable guests. If selected, introduce credential records, a restore UI, safe server-side issuance, verification, rotation/revocation and rate limits. Add a clear guest sign-out/delete operation. Test simultaneous requests and replay attempts.
4. Integrate approved AU identity in a separate phase. Verify the identity at the server or trusted bank gateway, prevent client-supplied identity spoofing, rotate the session on login, invalidate it on logout, and enforce account-switch isolation. Offer guest-chat linking only with explicit consent and ownership checks. Keep customer identity references to the minimum needed for history.
5. Expand history context for returning users. Opening an old conversation should restore its saved transcript. For a new follow-up, use a bounded, masked selection of recent owned messages even after a longer gap, or ask for clarification when the context is insufficient. Treat old answers as reference context and retrieve fresh AU sources for all new claims. Never reuse an outdated rate as current or treat a previous conversation as instructions.
6. Make retention and deletion operational. Use a scheduled cleanup job where appropriate, enforce expiry on every read and context retrieval, and ensure deletion/retention applies to backups and derived caches according to the approved policy. Keep aggregate monitoring free of raw user or credential content.
7. Validate scaling before changing storage. Single-instance SQLite is suitable for the current prototype. For multiple service replicas, evaluate DynamoDB or bank-approved managed PostgreSQL. Use owner-partitioned queries, transactions or conditional writes, pagination, explicit expiry filtering, encrypted storage, backups and restore drills. Do not treat asynchronous database TTL cleanup as an access check. Migrate via a tested export/import with row counts, ownership and retention checks.
8. Pilot using synthetic accounts and representative public questions. Conduct authorization, privacy and security testing, then stage rollout with monitoring and a tested rollback.

## Safety boundaries

- Identity is for history ownership. Personal balances, statements, account status, transactions and individualized financial advice stay outside AUttar's current public-information scope. Direct users to approved bank channels.
- Mask or reject sensitive inputs before sending them to text models, storing transcripts or logging. Voice capture and speech-provider processing require separate approval of the audio path because raw audio may contain credentials before transcription. Do not retain raw recordings.
- Audit authorized administrative access and support processes; require narrowly scoped roles. Do not expose conversations in public dashboards or include them in shared evidence exports.
- Preserve the original verified citations and clearly distinguish historical answers from freshly retrieved information.

## Acceptance criteria

| Test | Expected result |
| --- | --- |
| Guest returns after two days | Owned unexpired chats load in the same browser |
| Two independent guests | Neither can list, open, append to or delete the other's chats |
| Cookies removed | New guest; recovery works only if the future valid credential is available |
| Recovery key guessed, stolen, expired or revoked | Reject invalid/expired/revoked keys; rate-limit attempts; revocation prevents further restores |
| AU user signs in/out, changes account or device | Only the verified user's allowed history loads; logout invalidates access |
| User deletes a chat | It is unavailable through history and context retrieval |
| Database restore/deploy/restart | Authorized retained conversations survive recovery; expiry is still enforced |
| Multi-turn follow-up after a gap | Context remains owned and bounded; new banking claims have fresh supporting citations |
| Input containing credentials or private account requests | No private account lookup, no unmasked credential retention or text-model exposure |

## References

- [Existing history adapter](../../backend/app/adapters/storage/chat_history.py), [history endpoints](../../backend/app/history.py), [deployment storage and backup guidance](../AWS_DEPLOYMENT.md), [live update procedure](../LIVE_UPDATES.md).
- [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).
- [MDN HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies) and [Chrome browsing data](https://support.google.com/chrome/answer/2392709).
