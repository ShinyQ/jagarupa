# Error codes (008 additions)

Envelope and rendering as 001 (`errors.<CODE>` in `messages/{id,en}.json`). Reused: `VALIDATION_ERROR`, `ROLE_FORBIDDEN`, `DEMO_READ_ONLY`, `NOT_FOUND` (001); `CLAIM_BLOCKED`, `CLAIM_CONFIRMATION_REQUIRED`, `REGULATED_DISPLAY_INVALID` (006; details now carry rule-finding.v1 fields and `fingerprints`).

| Code | HTTP | When | details |
|---|---|---|---|
| `RULES_UNAVAILABLE` | 503 | pack store unreachable or packs failed to load at startup; pre-check and admission fail closed | `{}` |
| `RULE_NOT_OVERRIDABLE` | 409 | confirmation attempted for a BLOCKER (or MINOR, INFO) finding | `{ruleId, severity}` |
| `CONFIRMATION_REASON_INVALID` | 422 | reason id not offered for the rule, or text missing or outside 10 to 300 characters when required | `{ruleId, reasonId}` |
| `FINDING_NOT_OPEN` | 409 | fingerprint does not match an open MAJOR finding of the run (fixed, already confirmed, or evidence changed) | `{ruleId}` |
| `PACK_NOT_FOUND` | 404 | pack or version not visible to the tenant (other tenants' packs look identical) | `{}` |
| `ASK_INPUT_BLOCKED` | 422 | "Tanya aturan" question refused by the G1 input gate (Prompt Shields, moderation, `jr-id-terms`) or outside 1 to 1,000 characters | `{}` |
| `ASK_RATE_LIMITED` | 429 | more than 10 questions per user per minute or 200 per tenant per hour | `{retryAfterSeconds}` |
| `ASK_UNAVAILABLE` | 503 | agent and direct mode both unavailable (playbook KB not ready or retrieval failed) before the stream starts | `{}` |

Stream-level errors of `POST /api/v1/playbook/ask` after the stream started are `ask.error` events (playbook-ask-event.v1) with `errorCode` `ASK_TIMEOUT` (no completion within 90 seconds, retryable), `ASK_UNAVAILABLE`, `ASK_INPUT_BLOCKED` or `ASK_RATE_LIMITED`.

Removed by descope (2026-09-30): `COUNTERSIGN_FORBIDDEN`, `COUNTERSIGN_NOT_PENDING` (no enterprise roles or countersign).

Publish-time errors (operator script `publish_rules_packs.py`, not HTTP; printed with pack, rule and field):

| Code | When |
|---|---|
| `RULES_PACK_INVALID` | schema or evaluator parameter validation failed; missing message keys; unknown source id; unordered dates |
| `RULES_PACK_VERSION_EXISTS` | same pack id and version already published with a different fingerprint |
| `RULES_PACK_VERSION_NOT_INCREASING` | version not greater than the latest published version |
| `RULES_PACK_WEAKENING` | tenant, brand or category pack lowers a severity, removes a term, adds an exception or narrows conditions of a lower-layer rule |
| `RULES_PACK_ID_COLLISION` | rule id already owned by another pack without a ruleExtensions entry |
| `RULES_BLOCKLIST_NOT_ALLOWED` | a lexicon with conditions or exceptions is flagged for blocklist sync |
