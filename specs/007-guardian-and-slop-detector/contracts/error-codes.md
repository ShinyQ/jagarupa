# Error codes (007 additions)

Envelope and rendering as 001 (`errors.<CODE>` in `messages/{id,en}.json`). Reused: `NOT_FOUND`, `ROLE_FORBIDDEN`, `VALIDATION_ERROR`, `RUN_HISTORY_EXPIRED` (001); `MODEL_POLICY_VIOLATION` (006, extended to Guardian deployments); `IMAGE_SAFETY_UNAVAILABLE` (005, reused as evidence code on `REG-SAFE-01` when analysis fails closed).

| Code | HTTP | When | details |
|---|---|---|---|
| `GUARDIAN_REPORT_UNAVAILABLE` | 409 | run is not a campaign run, or no Guardian verdict exists yet (queued or before the gate) | `{state}` |
| `GUARDIAN_EVIDENCE_NOT_FOUND` | 404 | `ref` does not belong to `verdictId` of this run (or other tenant) | |
| `GUARDIAN_CONFIG_INVALID` | startup | Slop definition, calibration file or gate catalog fails its schema, or a check references an unknown threshold | `{file, path}` |

Guardian-internal findings (not errors; rule ids with message keys): `GRD-JUDGE-01` (vision judge unavailable, verdict at most `refine`), `GRD-OCR-01` (Read OCR unavailable), `GRD-GATE-01` (hard gate not evaluated), `GRD-EMB-01` (image embeddings unavailable).
