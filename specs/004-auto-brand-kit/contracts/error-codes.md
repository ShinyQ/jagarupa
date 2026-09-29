# Error codes added by 004

Same envelope as 001 (`{"error": {"code", "message", "details"}}`); web renders `errors.<CODE>` from `messages/{id,en}.json`. 001 codes (`NOT_FOUND` for other-tenant resources, `ROLE_FORBIDDEN`, `DEMO_READ_ONLY`, `VALIDATION_ERROR`, `INPUT_BLOCKED`, `G1_UNAVAILABLE`, `QUEUE_FULL`, `INTERNAL_ERROR`, `SYSTEM_RESTART`) and 003 codes apply unchanged.

| Code | HTTP | When | details |
|---|---|---|---|
| `BRANDKIT_TIER_DISABLED` | 403 | auto kit not enabled for the tenant tier (`tiers.yaml brandKit.autoEnabled`) | `{tier}` |
| `BRANDKIT_INPUT_INELIGIBLE` | 422 | a selected asset is missing, of another tenant (reported as missing), not ready, not primary, not safety-passed, not composition-eligible, or the logo is not a logo; also a terminal run code if eligibility changed before the run started | `{assetIds: string[], reason}` |
| `BRANDKIT_NOT_ENOUGH_PRODUCTS` | 422 | fewer than `minProducts` eligible products selected | `{min, selected}` |
| `BRANDKIT_RUN_ACTIVE` | 409 | a kit run is already queued or running for the tenant | `{runId}` |
| `BRANDKIT_CAP_REACHED` | 429 | rolling 24 h kit run cap reached | `{limit, resetAt}` |
| `BRANDKIT_DRAFT_EXISTS` | 409 | a draft exists and `replaceDraft` is false, or "Ubah" while a draft exists | `{draftId}` |
| `BRANDKIT_CONFLICT` | 412 | stale `If-Match` on draft or regulated profile, or a concurrent confirm won | |
| `BRANDKIT_BLOCKED_TERMS` | 422 | confirm refused while BLOCKER banned terms remain in seller text | `{terms: [{section, term}]}` |
| `BRANDKIT_EDIT_INVALID` | 422 | edit violates kit rules (preset count, default, role counts, unknown candidate index, font not in whitelist) | `{field, reason}` |
| `BRANDKIT_ALREADY_ACTIVE` | 409 | rollback to the version that is already active | `{version}` |
| `BRAND_KIT_NONE` | 404 | resolve requested and the tenant has no active version | |
| `BRANDKIT_SYNTHESIS_FAILED` | n/a | terminal run code: model output invalid after repair and fallback | |
| `BRANDKIT_VALIDATION_FAILED` | n/a | terminal run code: validator found an unfixable issue | `{codes}` |
| `REGULATED_FORMAT_INVALID` | 422 | registration or certificate number format, expiry in the past, unknown product cluster, duplicate (product, type) | `{items: [{path, reason, expected}]}` |
| `REGULATED_ATTESTATION_REQUIRED` | 422 | save without `attestation: true` | |
