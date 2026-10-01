# 016 contract patches

Additive 016 patches, kept here verbatim (source: `specs/016-eval-and-observability/contracts/`).
Patches whose base contract is in the repo tree are merged into it; the file stays as the record of
what 016 added. The others are merged when their base contracts land.

| Patch | Target | Status |
|---|---|---|
| `run.v1.patch.json` | 001 run document (no repo-level run schema exists yet; the run model lives in `services/api/app/runs/models.py`, which already carries `traceId`) | Pending: merges when a run schema is added under `contracts/` |
| `asset-audit-record.v1.patch.json` | `contracts/audit/asset-audit-record.v1.schema.json` (010) | Merged (T002): optional `run.traceId` (32 lowercase hex); sealed by `services/api/app/audit/record_builder.py` |
| `audit-entry.v1.patch.json` | `contracts/audit/audit-entry.v1.schema.json` (010 / 013) | Merged (T002): `action` is a free string, so the `eval.*` and `trace.viewed` names are listed in `action.examples` (runtime registry: `AUDIT_ACTIONS` in `services/api/app/tenancy/audit.py`) and the after-shapes are in `$defs` |
| `health-config.v1.patch.json` | `contracts/health/health-config.v1.schema.json` (013) | Merged (T020): optional `$defs/HealthMetrics/properties/excludedTenantIds` (also in the vendored copy `services/api/app/health/contracts/`); `services/api/config/health_metrics.yaml` sets `[t-jr-eval]`, honored by `services/api/app/health/ops.py` |

Rules: add optional properties or enum values only, keep schemas flat (no `anyOf`, `oneOf`, `allOf`),
and re-validate every existing example of the base contract after merging.
