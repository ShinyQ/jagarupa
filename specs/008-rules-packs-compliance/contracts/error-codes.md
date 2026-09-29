# Error codes (008 additions)

Envelope and rendering as 001 (`errors.<CODE>` in `messages/{id,en}.json`). Reused: `VALIDATION_ERROR`, `ROLE_FORBIDDEN`, `DEMO_READ_ONLY`, `NOT_FOUND` (001); `CLAIM_BLOCKED`, `CLAIM_CONFIRMATION_REQUIRED`, `REGULATED_DISPLAY_INVALID` (006; details now carry rule-finding.v1 fields and `fingerprints`).

| Code | HTTP | When | details |
|---|---|---|---|
| `RULES_UNAVAILABLE` | 503 | pack store unreachable or packs failed to load at startup; pre-check and admission fail closed | `{}` |
| `RULE_NOT_OVERRIDABLE` | 409 | confirmation attempted for a BLOCKER (or MINOR, INFO) finding | `{ruleId, severity}` |
| `CONFIRMATION_REASON_INVALID` | 422 | reason id not offered for the rule, or text missing or outside 10 to 300 characters when required | `{ruleId, reasonId}` |
| `FINDING_NOT_OPEN` | 409 | fingerprint does not match an open MAJOR finding of the run (fixed, already confirmed, or evidence changed) | `{ruleId}` |
| `COUNTERSIGN_FORBIDDEN` | 403 | countersign by a member without the `compliance` role, or on a UMKM tenant | `{}` |
| `COUNTERSIGN_NOT_PENDING` | 409 | confirmation is `final` or already `countersigned` | `{status}` |
| `PACK_NOT_FOUND` | 404 | pack or version not visible to the tenant (other tenants' packs look identical) | `{}` |

Publish-time errors (operator script `publish_rules_packs.py`, not HTTP; printed with pack, rule and field):

| Code | When |
|---|---|
| `RULES_PACK_INVALID` | schema or evaluator parameter validation failed; missing message keys; unknown source id; unordered dates |
| `RULES_PACK_VERSION_EXISTS` | same pack id and version already published with a different fingerprint |
| `RULES_PACK_VERSION_NOT_INCREASING` | version not greater than the latest published version |
| `RULES_PACK_WEAKENING` | tenant, brand or category pack lowers a severity, removes a term, adds an exception or narrows conditions of a lower-layer rule |
| `RULES_PACK_ID_COLLISION` | rule id already owned by another pack without a ruleExtensions entry |
| `RULES_BLOCKLIST_NOT_ALLOWED` | a lexicon with conditions or exceptions is flagged for blocklist sync |
