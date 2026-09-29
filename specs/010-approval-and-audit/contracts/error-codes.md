# Error codes (010 additions)

Envelope and rendering as 001 (`errors.<CODE>` in `messages/{id,en}.json`). Reused: `NOT_FOUND` (other tenants' requests, records and notifications look identical to missing ids), `ROLE_FORBIDDEN` (for example audit export by Marketing or Designer), `DEMO_READ_ONLY`, `VALIDATION_ERROR` (001); `RULE_NOT_OVERRIDABLE`, `CONFIRMATION_REASON_INVALID`, `FINDING_NOT_OPEN`, `COUNTERSIGN_NOT_PENDING` (008, returned unchanged by the clearance operation); `EXPORT_LOCKED` (009, unchanged, now lifted by `approved`).

| Code | HTTP | When | details |
|---|---|---|---|
| `APPROVAL_INVALID_TRANSITION` | 409 | action not allowed from the current state, tier or role per `approval-state-machine.v1.json` | `{state, action}` |
| `APPROVAL_CONFLICT` | 409 | etag or round in the request does not match (another decision happened first) | `{state, round}` |
| `APPROVAL_SELF_REVIEW_FORBIDDEN` | 403 | approve, send back, reject, waive or countersign by a submitter or the run starter (enterprise) | `{}` |
| `APPROVAL_OPEN_ITEMS` | 409 | approve or seller approve while open items exist | `{items: [{kind, ruleId, composedAssetId}]}` |
| `APPROVAL_NO_ELIGIBLE_ASSETS` | 409 | no composed asset with a final verdict and no BLOCKER | `{excluded: [{channelId, reason}]}` |
| `APPROVAL_STALE` | 409 | a frozen content hash differs from the current composed asset | `{channelIds}` |
| `APPROVAL_COMMENT_REQUIRED` | 422 | comment or reason missing or outside 10 to 1000 characters where required; no chip on seller revise | `{action, min, max}` |
| `APPROVAL_NOT_APPLICABLE` | 409 | submit or decision for a replay or a result without composed assets | `{reason}` |
| `APPROVAL_REVISION_INVALID` | 422 | brief `revisionOf` points to a request not in a revisable state or of another brand | `{}` |
| `DEMO_PERSONA_NOT_AVAILABLE` | 403 | persona switch outside a demo session or outside `t-bank-nusantara-prima` | `{}` |

Messages (Bahasa first): `APPROVAL_SELF_REVIEW_FORBIDDEN` "Anda mengajukan atau membuat materi ini, jadi keputusan harus diambil anggota Compliance lain." / "You submitted or created this asset, so another Compliance member must decide."; `APPROVAL_OPEN_ITEMS` "Masih ada temuan yang perlu dikonfirmasi." / "Some findings still need confirmation."; `APPROVAL_STALE` "Materi berubah sejak diajukan. Ajukan ulang." / "The asset changed since submission. Submit again."
