# Error codes (013)

All codes use the 001 error envelope and have `errors.*` keys in `messages/{id,en}.json` (i18n parity test).

| Code | HTTP | When | details |
|---|---|---|---|
| `HEALTH_PERIOD_INVALID` | 422 | `from` after `to`, span above 90 days, dates in the future beyond today | `{maxDays}` |
| `HEALTH_FILTER_INVALID` | 422 | malformed brand, channel or engine id | `{field}` |
| `BRAND_NOT_FOUND` | 404 | `brandId` missing or of another tenant (004 code reused, no disclosure) | |
| `RULE_NOT_FOUND` | 404 | rule id unknown to the resolved packs and with no occurrence for the tenant | |
| `TIER_NOT_ALLOWED` | 403 | UMKM tenant calls approvals or eval operations (001 code reused) | |
| `OPS_FORBIDDEN` | 403 | operator operation without the platform ops flag, from a demo session, or user not on the api allowlist; audited as `health.ops_refused` | |
| `HEALTH_REFRESH_TOO_SOON` | 200 notice | not an error: `refresh=true` within 30 s returns the cached snapshot with `cached: true`; the web shows `health.refreshTooSoon` | |
| `HEALTH_COMPUTE_TIMEOUT` | 503 | a section computation exceeded 20 s; the page shows the section error with retry | `{section}` |
