# Error codes (011)

## api error envelope codes (001 format)

| Code | HTTP | When | details |
|---|---|---|---|
| `CAMPAIGN_LIBRARY_NOT_FOUND` | 404 | campaign or asset missing or owned by another tenant (no disclosure) | |
| `STYLE_REF_NOT_ELIGIBLE` | 422 | a pinned style reference is not an approved campaign asset of the tenant and brief brand, was deleted or lost eligibility | `{assetId, reason: not_approved|other_brand|deleted|not_found}` |
| `STYLE_REF_LIMIT` | 422 | more than 2 pinned style references | `{max: 2}` |
| `SEARCH_UNAVAILABLE` | 503 | the search index is unavailable for similar or style memory | |
| `TOOL_CALLER_FORBIDDEN` | 403 | internal tool route called by an identity not in `API_TOOL_CALLER_OIDS`, MCP identity on a public route, or `save_asset` for caller class `connection` | |
| `TENANT_CONTEXT_INVALID` | 401 | internal tool route: workflow token missing, invalid, expired or `tid` differs from `X-JR-Tool-Tenant` | |

## MCP transport level

| Status | When |
|---|---|
| 401 `UNAUTHENTICATED` | missing or unknown `x-api-key`; workflow key without a valid tenant context token; tenant key with a token; token invalid |
| 413 | request above the SDK body limit (4 MiB) |
| 421 | Host header not in `allowed_hosts` |
| 429 | rate limit exceeded (`Retry-After` seconds) |

## MCP tool `errorCode` values (new tools)

| Code | Tools | When |
|---|---|---|
| `""` | all | success |
| `BAD_ARGS` | all | schema or semantic validation failed (for example both or neither of `queryText` and `assetId`; unknown channel or occasion id; undeclared argument) |
| `ASSET_NOT_FOUND` | find_similar_assets | source asset missing or of another tenant |
| `NOT_FOUND` | save_asset | composed asset missing or of another tenant |
| `NOT_ELIGIBLE` | save_asset | composed asset `blocked`, `missing`, not final-gated, or from a replay run |
| `CALLER_NOT_ALLOWED` | save_asset | caller class `connection` |
| `SEARCH_UNAVAILABLE` | find_similar_assets | index unavailable |
| `STORAGE_ERROR` | save_asset | record store write failed (retryable) |
| `RATE_LIMITED` | all | refused by the limiter when surfaced as a tool result |
| `TIMEOUT` | all | tool exceeded 10 s |
| `INTERNAL` | all | unexpected error (no details) |

`validate_channel_spec` keeps the frozen 009 output schema; its failures are MCP tool errors (`isError: true`) with text `{"errorCode": "<code>"}` using `BAD_ARGS`, `NOT_FOUND`, `RATE_LIMITED`, `TIMEOUT`, `INTERNAL`.

UI messages: `errors.<CODE>` in `messages/{id,en}.json`; reason codes render from `campaignLibrary.reasons.<code>`.
