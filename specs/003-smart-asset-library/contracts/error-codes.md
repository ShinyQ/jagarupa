# Error codes added by 003

Same envelope as 001 (`{"error": {"code", "message", "details"}}`); web renders `errors.<CODE>` from `messages/{id,en}.json`. 001 codes (`NOT_FOUND` for other-tenant resources, `ROLE_FORBIDDEN`, `DEMO_READ_ONLY`, `VALIDATION_ERROR`, `QUEUE_FULL`, `INTERNAL_ERROR`) apply unchanged.

| Code | HTTP | When | details |
|---|---|---|---|
| `LIBRARY_BATCH_TOO_LARGE` | 422 | more than `maxBatchFiles` files declared | `{max}` |
| `LIBRARY_FILE_TOO_LARGE` | 413 | declared or received size over `maxFileBytes` | `{fileName, max}` |
| `LIBRARY_UNSUPPORTED_TYPE` | 415 | mime not in the accepted list or content sniff mismatch | `{fileName}` |
| `LIBRARY_CAP_REACHED` | 409 | active asset cap or rolling 30-day ingest cap exceeded | `{cap: "active" or "ingest30d", limit, current}` |
| `LIBRARY_HASH_MISMATCH` | 422 | received bytes do not match the declared sha256 | `{assetId}` |
| `LIBRARY_BATCH_STATE` | 409 | file PUT or commit on an expired or committed batch | `{state}` |
| `LIBRARY_CONFLICT` | 412 | stale `If-Match` on asset or product update | |
| `LIBRARY_INVALID_OPERATION` | 422 | e.g. merge a product into itself, split all members, cluster on a non-product category | `{reason}` |
| `LIBRARY_ASSET_UNAVAILABLE` | 409 | read link or similar requested for a quarantined, deleted or unprocessed asset | `{status}` |
| `SEARCH_UNAVAILABLE` | 503 | index query failed after retry | |
