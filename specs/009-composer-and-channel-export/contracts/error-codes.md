# Error codes (009, additive to the 001 envelope)

Api error body `{"error": {"code", "message", "details"}}`; the web renders `errors.<CODE>` from `messages/{id,en}.json`.

| Code | HTTP | When | details |
|---|---|---|---|
| `EXPORT_LOCKED` | 403 | download or share purpose while approval is not `approved` (the web records the approval through 010 `approve_by_export` first), or the asset is not eligible or has an open BLOCKER | `{reason: awaiting_approval, approval_withdrawn, open_blocker, not_eligible}` |
| `EXPORT_NOTHING_EXPORTABLE` | 409 | ZIP requested but no asset is exportable | |
| `CHANNEL_UNKNOWN` | 422 | channel id not in the catalog | `{channelId}` |
| `IMAGE_TOO_LARGE` | 413 | validation bytes above 8 MB | `{maxBytes}` |
| `IMAGE_UNREADABLE` | 422 | validation bytes are not a decodable JPEG or PNG | |
| `SOURCE_ASSET_DELETED` | n/a | missing reason when a re-compose needs a deleted library asset | |
| `COMPOSER_FAILED` | n/a | Composer hook error recorded on the run; outcome `partial` (006 FR-065) | `{stage}` |

Missing reasons (not errors, shown on cards): `cutout_missing`, `source_too_small`, `no_compatible_master`, `source_asset_deleted`, `compose_failed`.

Removed by descope (2026-09-30): `TIER_NOT_ALLOWED`, `COBRAND_PERMISSION_MISSING`, missing reason `cobrand_permission_missing`.
