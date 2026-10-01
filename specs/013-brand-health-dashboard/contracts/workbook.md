# Workbook contract: `wb-jr-dev` (013)

File: `infra/monitoring/wb-jr.workbook.json` (002 placeholder replaced), deployed by the existing 002 `Microsoft.Insights/workbooks` module into `RG-RnD-JagaRupa`, data source `appi-jr-dev`. Operator view links to it through `OPS_WORKBOOK_URL`.

## Parameters

| Name | Type | Default | Notes |
|---|---|---|---|
| `TimeRange` | time range | last 24 hours | |
| `Tenant` | dropdown from query | all | distinct tenant attribute values in range |
| `Engine` | dropdown from query | all | distinct `image.engine_id` |

Attribute access (until 016 normalizes names): `tenant = coalesce(tostring(customDimensions["jagarupa.tenant_id"]), tostring(customDimensions["jagarupa.tenant"]), tostring(customDimensions["jagarupa.tenant.id"]))`; run id likewise from `jagarupa.run_id`, `jagarupa.run`, `jagarupa.run.id`. No tier parameter or tier attribute is used (single UMKM product, descope 2026-09-30).

## Rows (doc 08 section 5)

| Row | Tiles | Query source |
|---|---|---|
| 1 | Runs, first-pass rate, final pass rate, average iterations; p50/p95 run latency; average cost per run USD and IDR (fx 17,900) | Q2, Q1, Q6 |
| 2 | Iterations histogram and exit reasons; slop score trend with reference lines 60 and 75; step latency; top rule findings by rule and severity (008 metric `jr_rules_findings_total`) | Q3, Q4, Q10, 008 metric |
| 3 | 429s per deployment; reasoning tokens and judge escalation (borderline only); per-engine p50/p95, cost per image and 429 rate; safety blocks by stage and category; SSE abnormal close share | Q5, Q14, Q15, Q11 to Q13, Q7, Q8 |
| 4 | Platform metrics: Container Apps replicas, restarts, 5xx; Cosmos total requests and 429; Search throttling; AOAI model requests | Azure Monitor metrics |
| 5 | Top 10 most expensive runs with `operation_Id` link | Q6 variant |

CI check: JSON parses, every query references only the three parameters, no query selects `customDimensions` keys outside `jagarupa.*`, `image.*`, `gen_ai.*` (plus the 008 metric attributes `ruleId` and `severity`), and no tile contains prompt, brief or URL fields.
