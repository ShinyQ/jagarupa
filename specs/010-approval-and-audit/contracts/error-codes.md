# Error codes (010 additions)

Envelope and rendering as 001 (`errors.<CODE>` in `messages/{id,en}.json`). Reused: `NOT_FOUND` (other tenants' requests, records and notifications look identical to missing ids), `ROLE_FORBIDDEN` (for example operator audit operations without the platform operations flag), `DEMO_READ_ONLY`, `VALIDATION_ERROR` (001); `RULE_NOT_OVERRIDABLE`, `CONFIRMATION_REASON_INVALID`, `FINDING_NOT_OPEN` (008, returned unchanged by the clearance operation); `EXPORT_LOCKED` (009; lifted by `approved`, which the seller's first download, ZIP or share action records through `approve_by_export`).

| Code | HTTP | When | details |
|---|---|---|---|
| `APPROVAL_INVALID_TRANSITION` | 409 | action not allowed from the current state or role per `approval-state-machine.v1.json` | `{state, action}` |
| `APPROVAL_CONFLICT` | 409 | etag or round in the request does not match (another decision happened first) | `{state, round}` |
| `APPROVAL_OPEN_ITEMS` | 409 | `approve_by_export` (download, ZIP or share) while open items exist; the web shows the confirmation sheet and retries | `{items: [{kind, ruleId, composedAssetId}]}` |
| `APPROVAL_NO_ELIGIBLE_ASSETS` | 409 | no composed asset with a final verdict and no BLOCKER | `{excluded: [{channelId, reason}]}` |
| `APPROVAL_STALE` | 409 | a frozen content hash differs from the current composed asset | `{channelIds}` |
| `APPROVAL_METHOD_REQUIRED` | 422 | `approve_by_export` without a `method`, or with a `composedAssetIds` entry that is not eligible | `{allowed: [download, zip, share]}` |
| `APPROVAL_COMMENT_REQUIRED` | 422 | no chip on seller revise, or a note or reason outside its length limit | `{action, min, max}` |
| `APPROVAL_NOT_APPLICABLE` | 409 | decision for a replay or a result without composed assets | `{reason}` |
| `APPROVAL_REVISION_INVALID` | 422 | brief `revisionOf` points to a request not in a revisable state or of another brand | `{}` |

Messages (Bahasa first): `APPROVAL_OPEN_ITEMS` "Masih ada temuan yang perlu dikonfirmasi." / "Some findings still need confirmation."; `APPROVAL_STALE` "Materi berubah. Periksa lagi sebelum mengunduh atau membagikan." / "The asset changed. Check it again before downloading or sharing."

Removed by descope (2026-09-30): `APPROVAL_SELF_REVIEW_FORBIDDEN`, `DEMO_PERSONA_NOT_AVAILABLE`, reuse of `COUNTERSIGN_NOT_PENDING`.
