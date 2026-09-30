# Error codes (015 additions)

Envelope and rendering as 001 (`errors.<CODE>` in `messages/{id,en}.json`, Bahasa first). Reused: `VALIDATION_ERROR`, `INPUT_BLOCKED` (details `{reasonCode, stage: "G1"}`), `G1_UNAVAILABLE`, `NOT_FOUND`, `DEMO_READ_ONLY`, `UNAUTHENTICATED`, `TENANT_FORBIDDEN` (001); `BRIEF_AGENT_FAILED` semantics reused as `VOICE_MAPPING_FAILED` for the synchronous step (006); `RULES_UNAVAILABLE` (008) when the rules text scan cannot load packs (screening then returns `unavailable`).

| Code | HTTP | When | details |
|---|---|---|---|
| `VOICE_DISABLED` | 503 | voice turned off by configuration | |
| `VOICE_CONSENT_REQUIRED` | 409 | no accepted current consent version | `{currentVersion}` |
| `VOICE_CONSENT_VERSION` | 422 | consent request with a version that is not current | `{currentVersion}` |
| `VOICE_LIMIT_REACHED` | 429 | per-minute, in-flight or daily limit | `{scope: minute, daily, limit, resetAt}` |
| `VOICE_FORMAT_UNSUPPORTED` | 415 | content type not accepted or undecodable audio | `{accepted}` |
| `VOICE_TOO_LARGE` | 413 | body above `maxBytes` | `{maxBytes}` |
| `VOICE_TOO_SHORT` | 422 | decoded duration under `minSeconds` | `{minSeconds}` |
| `VOICE_TOO_LONG` | 422 | decoded duration above `maxSeconds` + 1 | `{maxSeconds}` |
| `VOICE_NO_SPEECH` | 422 | silence or empty transcript (not counted against the daily limit) | |
| `SPEECH_UNAVAILABLE` | 503 | Speech throttled, erroring or timed out after one retry | |
| `VOICE_SAMPLE_FORBIDDEN` | 403 | `sample=true` outside a demo session | |
| `VOICE_BRIEF_STATE` | 409 | operation not allowed in the draft's status, or text changed since screening | `{status}` |
| `VOICE_MAPPING_FAILED` | 502 | Brief agent failed after repair and fallback, or exceeded 60 s | |
| `VOICE_BRIEF_UNCONFIRMED` | 422 | admission with a `voiceBriefId` whose draft still has open highlights | `{openHighlights}` |
| `VOICE_BRIEF_USED` | 409 | admission or discard of a draft already linked to a run | `{runId}` |
