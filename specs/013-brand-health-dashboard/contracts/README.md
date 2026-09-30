# Contracts: 013 Brand Health Dashboard

Frozen before implementation (constitution XIII). Implementation copies them into the repo-level `contracts/` tree checked by CI on every pull request without Azure. Everything is flat (no `anyOf`, `oneOf`, `allOf`); tenant responses carry no tenant ids. No SSE events and no MCP tools are added by this feature.

| File | Repo location | CI check |
|---|---|---|
| [openapi.health.yaml](openapi.health.yaml) | surface of `contracts/openapi/api.snapshot.json` | 001 snapshot diff; flat lint; every operation is GET |
| [health-snapshot.v1.schema.json](health-snapshot.v1.schema.json), [examples/tenant-health.example.json](examples/tenant-health.example.json), [examples/seller-health-card.example.json](examples/seller-health-card.example.json) | `contracts/health/` | examples validate; api responses in reducer tests validate; tenant shapes contain no `tenantId` property |
| [eval-summary.v1.schema.json](eval-summary.v1.schema.json), [examples/eval-summary.example.json](examples/eval-summary.example.json) | `contracts/health/` (016 writer and 013 reader) | example validates; schema has no tenant, run, URL-to-image or text fields besides `reportUrl` |
| [health-config.v1.schema.json](health-config.v1.schema.json) | `contracts/health/` | `services/api/config/{health_metrics,value_model,ops_budget}.yaml` validate |
| [audit-entry.v1.patch.json](audit-entry.v1.patch.json) | merged into the 001 audit entry schema | 001 audit tests; 008 pre-check refusal test writes `rules.precheck_refused` |
| [workbook.md](workbook.md) | `infra/monitoring/wb-jr.workbook.json` | JSON parse, parameter and attribute lint |
| [error-codes.md](error-codes.md) | `services/api/app/core/errors.py` + `messages/*.json` | i18n parity for `errors.*` |

Internal service functions (stable signatures, `services/api/app/health/`):

- `HealthService.tenant_snapshot(ctx, query) -> TenantHealthSnapshot`
- `HealthService.engines(ctx, query) -> EngineBreakdown`, `.rules(ctx, query, page) -> RulePage`, `.occurrences(ctx, rule_id, query, page) -> OccurrencePage`, `.approvals(ctx, query) -> ApprovalHealth`, `.seller_card(ctx, period) -> SellerHealthCard`, `.eval_tile(ctx) -> EvalTile`, `.export_dataset(ctx, query, fmt) -> ExportDataset`
- `OperatorHealthService.overview(ops_ctx, query)`, `.tenants(ops_ctx, query, sort, page)`, `.export_dataset(ops_ctx, query, fmt)`; `ops_ctx` is built only by `require_platform_ops(request)`.
- `HealthCache.get_or_compute(key, ttl, fn, *, force: bool)` with single flight.
- `PrecheckRefusalAudit.record(ctx, findings)` called by the 008 pre-check path on BLOCKER refusal.

Web contract: Server Actions `lib/actions/health/{get-tenant-health,get-engines,list-rules,list-occurrences,get-approvals,get-seller-card,get-eval,get-export-dataset,get-options}.ts` and `lib/actions/ops-health/{get-overview,list-tenants,get-export-dataset}.ts`, each returning the 001 `ActionResult` envelope. `lib/demo/demo.config.ts` needs no change (GET only). Session: `SessionUser.platformOps?: boolean` set only at Entra staff sign-in from `PLATFORM_OPS_ALLOWLIST`; `internalFetch` adds `X-JR-Platform-Ops: 1` only for `/api/v1/ops/*` and only when the flag is set.
