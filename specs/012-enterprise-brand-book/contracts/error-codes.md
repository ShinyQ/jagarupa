# Error codes (012)

All codes use the 001 error envelope and have `errors.*` keys in `messages/{id,en}.json` (i18n parity test).

## api error envelope codes

| Code | HTTP | When | details |
|---|---|---|---|
| `TIER_NOT_ALLOWED` | 403 | UMKM tenant calls any 012 operation (001 code reused) | |
| `ROLE_FORBIDDEN` | 403 | non-Admin mutates brand book, probes, drafts, sub-brands; non-Compliance approves or rejects (001 code reused) | `{required}` |
| `BRAND_NOT_FOUND` | 404 | brand, version, draft, file or brand book version missing or of another tenant (no disclosure) | |
| `KNOWLEDGE_NOT_READY` | 409 | registry state is not `ready` (upload, activate, re-index, Ask) | `{state}` |
| `BRANDBOOK_OPERATION_RUNNING` | 409 | another activation or re-index is running for the tenant | `{runId}` |
| `BRANDBOOK_REINDEX_TOO_SOON` | 429 | re-index within 10 minutes of the last one | `{retryAfterSeconds}` |
| `BRANDBOOK_DECLARATION_INVALID` | 422 | missing pdf or rules file, duplicate fileKey, size above limit, content type mismatch, residency not acknowledged | `{fileKey, reason}` |
| `BRANDBOOK_FILE_MISMATCH` | 422 | PUT size or sha256 differs from the declaration | `{fileKey}` |
| `BRANDBOOK_FILE_TOO_LARGE` | 413 | PUT above the declared or configured size | `{fileKey, maxBytes}` |
| `BRANDBOOK_NOT_ACTIVATABLE` | 422 | activate on a version not `ready_to_activate` or `failed`; low text coverage not confirmed | `{status, reason}` |
| `BRAND_DRAFT_EXISTS` | 409 | create draft while one exists | `{draftState}` |
| `BRAND_DRAFT_INVALID` | 422 | save or submit with validation errors | `{errors[]}` (codes below) |
| `BRAND_DRAFT_STATE` | 409 | approve or reject when not `awaiting_approval`; submit when `awaiting_approval` | `{editState}` |
| `BRAND_SELF_APPROVAL` | 403 | approver is the submitter | |
| `SUBBRAND_LIMIT` | 422 | more than 10 active sub-brands or nesting | `{max}` |
| `SUBBRAND_OVERLAY_INVALID` | 422 | admission of a run for a sub-brand whose overlay failed re-validation | `{errors[]}` |
| `COBRAND_DISABLED` | 422 | brief names a partner while co-brand rules are disabled (checked before any image call) | |
| `PRECONDITION_FAILED` | 412 | stale `If-Match` (001 code reused) | |

## Validation codes inside `BRAND_DRAFT_INVALID.details.errors[]` and draft `validation`

| Code | Meaning |
|---|---|
| `RUBRIC_WEIGHTS_SUM` | weights do not sum to 100 |
| `RUBRIC_WEIGHT_RANGE` | a weight outside 5 to 40 |
| `RUBRIC_LEGAL_WEIGHT_MIN` | `legal_and_claims` below 20 |
| `RUBRIC_PASS_RANGE` | pass threshold outside 80 to 95 |
| `RUBRIC_RATIO_RANGE` | `min_criterion_ratio` outside 0.5 to 0.8 |
| `RUBRIC_LOCKED_VALUE` | a locked value changed; `params {path, source}` |
| `RUBRIC_CRITERIA_FIXED` | criterion added, removed or renamed |
| `RUBRIC_GATE_ID_FORMAT` | brand gate id not `BRD-<AREA>-NN` or duplicate |
| `RUBRIC_GATE_METHOD` | brand gate method not `text` or `vision` |
| `RUBRIC_GATE_RULE_REF` | linked rule id not in the active brand book version |
| `RUBRIC_TEXT_BLOCKED` | check, scoring guide or gate text refused by the input gate |
| `RUBRIC_TERM_INVALID` | banned term empty, too long, duplicate or above 100 per group |
| `RUBRIC_PACK_UNKNOWN` | pack id not offered or not published |
| `RUBRIC_PACK_VERSION` | referenced version below the minimum |
| `RUBRIC_PACK_DUPLICATE` | duplicate or conflicting pack reference |
| `BRAND_PROFILE_INVALID` | enterprise-profile.v1 violation; `params {path}` |
| `SUBBRAND_FIELD_NOT_ALLOWED` | overlay field outside the allowlist |
| `SUBBRAND_ACCENT_NOT_IN_PARENT` | accent color key not in the parent palette |
| `SUBBRAND_TIGHTEN_ONLY` | overlay lowers pass, removes gate or term, disables a parent pack, or lowers `legal_and_claims` |
| `COBRAND_RANGE` | co-brand value outside its range |

## Validation run failure codes (run `failed` or version `rejected`)

| Code | Meaning |
|---|---|
| `BRANDBOOK_FILE_INVALID` | wrong signature, encrypted PDF, over 300 pages, unreadable Markdown, SVG with scripts or external references, logo without transparency |
| `BRANDBOOK_RULES_INVALID` | `brand-rules.md` grammar errors, duplicate ids, brand id colliding with a pack id |
| `BRANDBOOK_UNSAFE_CONTENT` | Prompt Shields detected an attack in extracted text |
| `BRANDBOOK_INDEX_FAILED` | knowledge source synchronization reported failed items |
| `BRANDBOOK_INDEX_TIMEOUT` | synchronization did not finish in 20 minutes |
| `BRANDBOOK_PROBE_BELOW_MINIMUM` | probe score below the tenant minimum |

## Validation warnings (version `validation.warnings[]`)

`BRANDBOOK_LOW_TEXT_COVERAGE` (below 50% of pages), `BRANDBOOK_PACK_REF_UNKNOWN` (rules file references an unknown pack rule id), `BRANDBOOK_NO_LOGOS` (no logo files; the previous version's logos stay in use).

## Ask stream error codes (`ask.error.data.errorCode`)

`ASK_TIMEOUT` (90 s reached), `ASK_UNAVAILABLE` (agent and direct mode both failed), `ASK_INPUT_BLOCKED` (input gate refusal), `ASK_RATE_LIMITED` (10 per user per minute or 200 per tenant per hour), `ASK_NOT_READY` (registry or agent not ready). Pre-stream refusals return the envelope codes `KNOWLEDGE_NOT_READY`, `TIER_NOT_ALLOWED`, `RATE_LIMITED` (001) or `INPUT_BLOCKED` (001) instead.
