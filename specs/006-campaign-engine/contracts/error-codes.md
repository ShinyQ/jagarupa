# Error codes (006 additions)

Envelope and rendering as 001 (`errors.<CODE>` in `messages/{id,en}.json`). Reused: `VALIDATION_ERROR`, `INPUT_BLOCKED`, `G1_UNAVAILABLE`, `INSUFFICIENT_CREDITS`, `QUEUE_FULL`, `ROLE_FORBIDDEN`, `DEMO_READ_ONLY`, `NOT_FOUND`, `RUN_NOT_CANCELLABLE`, `RUN_HISTORY_EXPIRED`, `SYSTEM_RESTART` (001); `BRAND_KIT_NONE` (004); `ENGINE_NOT_ALLOWED`, `ENGINE_UNAVAILABLE`, `IMAGE_*` (005).

| Code | HTTP | When | details |
|---|---|---|---|
| `CLAIM_BLOCKED` | 422 | rules pre-check found a BLOCKER in claims or promo fields | `{findings: [{ruleId, field, messageKey}]}` |
| `CLAIM_CONFIRMATION_REQUIRED` | 422 | MAJOR claim findings not listed in `confirmedMajorRuleIds` | `{ruleIds}` |
| `PRODUCT_NOT_READY` | 422 | product required by the tier profile is missing, or its cutout is not ready for generative channels | `{skuClusterId, reason}` |
| `PRODUCT_NOT_ALLOWED` | 422 | product given but tier profile allows none, or more than `maxProducts` | |
| `REGULATED_DISPLAY_INVALID` | 422 | halal display without a valid certificate, or registration type not on file | `{field}` |
| `ESTIMATE_UNAVAILABLE` | 503 | no cost estimate could be computed (run cannot start) | |
| `PICK_NOT_AWAITED` | 409 | pick sent when the run is not awaiting one, or a second pick | `{state}` |
| `CANDIDATE_NOT_FOUND` | 404 | candidate not in the run (or other tenant) | |
| `REPLAY_PIN_LIMIT` | 409 | tenant already has 5 pinned replays | `{limit: 5}` |
| `REPLAY_SOURCE_INVALID` | 409 | run not a completed campaign run, or a replay itself | `{state}` |
| `REPLAY_ACTION_UNAVAILABLE` | 409 | pick, chips, approval or export requested on a replay run | |
| `BRIEF_AGENT_FAILED` | terminal | Brief agent failed after repair and fallback | |
| `ART_DIRECTOR_FAILED` | terminal | no valid shot spec after repair and fallback | |
| `NO_CANDIDATES` | terminal | every draft blocked or failed | `{blocked, failed}` |
| `RUN_DEADLINE_EXCEEDED` | terminal | 10 minutes of active processing without a composited candidate | |
| `MODEL_POLICY_VIOLATION` | startup | configured effort above `high` for Sol, `max` effort or an Astra deployment | |
