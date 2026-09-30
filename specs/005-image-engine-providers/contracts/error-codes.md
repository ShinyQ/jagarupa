# Error codes (005 additions)

Envelope and rendering as in 001 (`errors.<CODE>` in `messages/{id,en}.json`). Terminal event codes appear in `run.failed` / `run.cancelled` / `guardrail.blocked` payloads.

| Code | HTTP | When | details |
|---|---|---|---|
| `ENGINE_NOT_ALLOWED` | 422 | (001, extended reasons) engine unknown, not offered (not in the allowlist), not allowed for the tenant, preview disabled, or hidden by parity | `{engine, reason: unknown_engine or not_offered or not_allowed or preview_disabled or parity_hidden or default_not_allowed}` |
| `ENGINE_UNAVAILABLE` | 422 | requested engine offered and allowed but not deployed or with zero quota | `{engine, availability}` |
| `IMAGE_PLAN_INVALID` | 422 | render plan targets outside engine-independent limits (ratio above 3:1 after planning is allowed; sizes out of 64 to 4000) or too many targets | `{fields}` |
| `PROBE_SCENE_UNKNOWN` | 422 | probe scene id not in the catalog or ratio not offered for the scene | `{sceneId}` |
| `IMAGE_QUALITY_CEILING` | n/a (internal) | a caller asked for a quality above the quality policy (`high` is never allowed); logged and the operation refused | `{stage, quality}` |
| `IMAGE_QUOTA_EXHAUSTED` | terminal | an operation waited 180 s without an eligible or consented fallback | `{engine}` |
| `IMAGE_SAFETY_UNAVAILABLE` | terminal | Content Safety failed twice for a required analysis (fail closed) | `{engine}` |
| `IMAGE_ENGINE_ERROR` | terminal | engine failed after retries and no fallback served the operation | `{engine, status}` |
| `image_output_blocked` | `guardrail.blocked` reasonCode (stage G4) | second output block in a run (built-in filter or Content Safety severity 4+) | category |
| `image_prompt_blocked` | `guardrail.blocked` reasonCode (stage G4) | second prompt block (built-in filter or pre-call screen for FLUX/MAI) | category |
