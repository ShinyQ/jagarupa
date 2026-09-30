# 08. Observability and operations

> Scope: telemetry wiring for `ca-jr-api` and `ca-jr-mcp`, Foundry tracing, the spans and attributes we rely on, KQL for the demo dashboard, Azure Monitor alerts, the workbook, and day-2 runbooks (scale, rotate, roll back, swap models, regional fallback, quota exhaustion). Names, regions and SKUs follow [00-conventions](00-conventions.md). Researched 2026-09-29 against Microsoft Learn. Flags: **PREVIEW**, **UNVERIFIED**, **PROPOSED** (name or value not yet in 00).

> **As built (feature 002, 2026-09-30).** `infra/modules/ops/` provides action group `ag-jr-dev` (owner email, optional Teams webhook `JR_ALERT_TEAMS_WEBHOOK`), six alert rules (A1 image 429s, A4 RAI rejections, A5 api replicas, A6 api restarts, A7 api 5xx, A15 mcp 401s; feature 011 adds A17 MCP tool list drift and A18 MCP fallback burst in `infra/modules/ops/alerts.bicep`), workbook `wb-jr-dev` (`infra/monitoring/wb-jr.workbook.json`) and diagnostic settings for the AI accounts, Search, Cosmos, Storage and Key Vault into `log-jr-dev`; the Container Apps environment also logs through a diagnostic setting (no shared key). The web exports too (`instrumentation.ts`, `OTEL_SERVICE_NAME=jr-web`), next to `jr-api` and `jr-mcp`. **A14 (daily spend) is replaced by the budget forecast notification** on `budget-jr-dev` (Forecasted 100%), because budgets have no daily grain. Engine ids equal the model names (`FLUX.2-pro`, `MAI-Image-2.6-Flash`); Foundry IQ KB `kb-umkm-playbook`, agent `jr-playbook-agent`. Key rotation: `infra/scripts/rotate-mcp-key.sh` (workflow key) and `infra/scripts/mcp-tenant-key.sh` (011 tenant connection keys). Tenant-tier alerts and the `enterprise` escalation rate are descoped.

> **As built (feature 016, eval and observability).** Alert rules are data: `infra/monitoring/alert-rules.yaml` (schema `contracts/monitoring/alert-rules.v1.schema.json`, catalog `specs/016-eval-and-observability/contracts/alert-rules.catalog.md`) is loaded by `infra/modules/ops/alerts.bicep` (`loadYamlContent`) and deployed as scheduled query rules on `appi-jr-dev` routed to `ag-jr-dev`: A2, A9, A10, A14 (now built, from span estimates), A16 (one rule per engine in `IMAGE_MODELS_ENABLED`), A17 judge latency, A18 reasoning spike, A19 to A23 (section 4). Thresholds, windows and minimum samples change in the YAML without code changes; `services/api/tests/contract/test_alert_rules.py` checks the file on every PR. The 002 starter rules (A1, A4, A5, A6, A7, A15), the 011 MCP rules and the budget are unchanged. Attributes follow the registry `contracts/telemetry/telemetry-attributes.v1.yaml` (section 2.2); tier is gone from every query; eval traffic (`jagarupa.eval_run`) is excluded from live alerts and the workbook; `ENABLE_SENSITIVE_DATA` is `false` in `dev` (FR-039). The api can query `log-jr-dev` (Log Analytics Reader, row A14 in doc 04) for the operator trace view.

## TL;DR

- One telemetry sink: `appi-jr-{env}` (workspace-based, backed by `log-jr-{env}`, both in `indonesiacentral`). `api` and `mcp` export with `azure-monitor-opentelemetry`; Agent Framework (MAF) adds GenAI spans (`invoke_agent`, `chat`, `execute_tool`, `workflow.run`, `executor.process`).
- The Foundry project `proj-jr-{env}` (in `eastus2`) is connected to the same `appi-jr-{env}` so Foundry trace views and evaluations read the same data. **UNVERIFIED:** a project in `eastus2` connected to App Insights in `indonesiacentral` is not documented either way; check in spike S4 (doc 21 open Q4). Fallback: a second App Insights in `eastus2` for Foundry-side traces only.
- Business facts live on spans as `jagarupa.*` attributes (same prefix as [16](../research/technical/16-eval-and-observability.md) and [05](05-deployment-runbook.md)). Every KQL below reads them from `customDimensions`.
- Every GPT-6 call carries `gen_ai.request.reasoning_effort` (`xhigh` on `chat`, `high` on `vision-judge` / `chat-fallback`, 00) plus reasoning token counts, so reasoning cost and latency are split by effort (Q14, Q15).
- Alerts: 18 rules through one action group `ag-jr-{env}` (**PROPOSED**). The two that matter most on demo day are **image 429s per engine** (default `gpt-image-2` quota is 5 to 9 requests/min, plan for 5; `gpt-image-2.5-*` fixed at 5 RPM) and **`api` replica down**. `ca-jr-mcp` has **external** ingress (00), so unauthenticated call volume is also watched (A15).
- Every image call carries the `image.model` span attribute (plus `image.engine_id`, `image.provider`, `image.deployment`, `image.throttled`, [22 section 4.5](../research/technical/22-model-selection.md#45-rate-limiting-quota-cost-display-telemetry)), so latency, cost and 429s are split per image engine.
- Runbooks: scale, rotate `mcp-api-key`, roll back a revision, swap `chat` to `chat-fallback`, image engine fallback via `IMAGE_MODEL_FALLBACK_ORDER`, regional fallback per [21 section 10](../research/technical/21-region-placement.md#10-fallbacks), quota exhaustion during the demo.

## 1. Telemetry setup

### 1.1 Data path

```
 ca-jr-web (Next.js)      ca-jr-api (FastAPI + MAF)       ca-jr-mcp (MCP SDK v2)
   browser SDK (opt.)       azure-monitor-opentelemetry     azure-monitor-opentelemetry
        |                    + MAF instrumentation            |
        +---------------+-----------+-------------------------+
                        v  (OTLP over HTTPS, connection string)
               appi-jr-{env}  -->  log-jr-{env}   (indonesiacentral, 30 days)
                        ^
                        |  Foundry project connection (UNVERIFIED cross-region)
               proj-jr-{env} in ai-jr-eus2-{token} (eastus2): agent traces, evaluations
```

Platform signals (no code): Container Apps metrics and console/system logs to `log-jr-{env}`; diagnostic settings on `ai-jr-eus2-*`, `ai-jr-eus-*`, `srch-jr-*`, `cosmos-jr-*`, `stjr*`, `kv-jr-*` send metrics and resource logs to `log-jr-{env}` (set in Bicep, see [03](03-infrastructure-as-code.md)). Cross-region diagnostic settings are allowed; the workspace does not need to be in the resource region.

### 1.2 `ca-jr-api` (Python)

```python
# api/app/telemetry.py (illustrative; pin versions in requirements.txt)
import os
from azure.monitor.opentelemetry import configure_azure_monitor   # azure-monitor-opentelemetry
from agent_framework.observability import create_resource, enable_instrumentation

def init_telemetry() -> None:
    configure_azure_monitor(
        connection_string=os.environ["APPLICATIONINSIGHTS_CONNECTION_STRING"],
        resource=create_resource(),          # service.name from OTEL_SERVICE_NAME=jr-api
        enable_live_metrics=True,
    )
    enable_instrumentation(enable_sensitive_data=os.getenv("ENABLE_SENSITIVE_DATA") == "true")
```

| Env var | `dev` | `demo` | `pilot` | Notes |
|---|---|---|---|---|
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | azd output | azd output | azd output | Not a secret ([04 section 4](04-identity-rbac-config-secrets.md#4-environment-variable-catalog)) |
| `OTEL_SERVICE_NAME` | `jr-api` / `jr-mcp` | same | same | Becomes `cloud_RoleName` in App Insights |
| `OTEL_RESOURCE_ATTRIBUTES` | `deployment.environment=dev` | `...=demo` | `...=pilot` | Filter per env if a workspace is ever shared |
| `ENABLE_INSTRUMENTATION` | `true` | `true` | `true` | MAF default is `true` |
| `ENABLE_SENSITIVE_DATA` | `false` (016 FR-039; was `true`) | `false` | `false` | Prompts, responses, tool args. Off for every tenant; only the eval tenant may opt in with `EVAL_SENSITIVE_DATA=true` |
| `OTEL_SEMCONV_STABILITY_OPT_IN` | `gen_ai_latest_experimental` | same | same | Latest GenAI conventions |

Source: [MAF observability, environment variables](https://learn.microsoft.com/agent-framework/agents/observability#enable-observability-python), [azure-monitor-opentelemetry usage](https://learn.microsoft.com/python/api/overview/azure/monitor-opentelemetry-readme).

Rules:
- Call `init_telemetry()` once, before FastAPI and MAF clients are created.
- Add `opentelemetry-instrumentation-httpx` (or rely on the distro's bundled instrumentations) so every call to Foundry, Vision, Search, Cosmos and Blob shows up in `dependencies` with `resultCode`. This is how we count 429s from our side.
- New workflow per run (MAF reuse error, [18 R13](../research/technical/18-risks-and-spikes.md)); open a `jagarupa.run` span around it and propagate `run_id` into every child span.
- Sampling: 100% for `dev` and `demo`. For `pilot`, `sampling_ratio=0.25` (or rate-limited sampling) is fine, but then aggregate with `sum(itemCount)` instead of `count()`.

### 1.3 `ca-jr-mcp`

Same distro, `OTEL_SERVICE_NAME=jr-mcp`. `ca-jr-mcp` uses **external ingress** protected by the `x-api-key` header (00), because Foundry Agent Service must reach it; both `api` and the Foundry prompt agent `jr-playbook-agent` (connection `jr-mcp`) call the same public FQDN. Each tool handler gets a span `mcp.tool <name>` with `jagarupa.tenant_id`, `jagarupa.run_id` (from the W3C `traceparent` that MAF forwards in `params._meta`, [16 section 6](../research/technical/16-eval-and-observability.md#6-tracing-and-telemetry)), `mcp.result.items`, and `mcp.caller` (`api` or `foundry`). Never log the `x-api-key` header; the auth middleware logs only `mcp.auth.ok=true|false`.

### 1.4 Foundry project tracing

1. Foundry portal, project `proj-jr-{env}`, **Agents**, **Traces**, **Connect**, select `appi-jr-{env}`. Alternative path: **Project details**, **Connected resources**, **Add connection**, **Application Insights** ([set up tracing](https://learn.microsoft.com/azure/foundry/observability/how-to/trace-agent-setup#connect-application-insights-to-your-foundry-project)).
2. Optional (**PREVIEW**): set **Auth type** to **Project Managed Identity**; the portal grants **Monitoring Metrics Publisher** to the project identity ([Entra trace ingestion](https://learn.microsoft.com/azure/foundry/observability/how-to/trace-ingestion-entra-authentication)).
3. Each project connects to exactly **one** App Insights resource; the portal shows the last 90 days, retention follows the workspace (30 days per 00).
4. **UNVERIFIED (cross-region):** the project is in `eastus2`, `appi-jr-{env}` in `indonesiacentral`. Test: run the prompt agent `jr-playbook-agent` once, then confirm a trace appears in the Foundry Traces view within 5 minutes and in `appi-jr-{env}` (`dependencies | where cloud_RoleName has "agent"`). If it fails: create `appi-jr-{env}-eus2` (**PROPOSED**, not in 00) in `eastus2` for Foundry-side traces only and keep app traces in `indonesiacentral` (doc 21 section 10, last row).
5. To see our in-process MAF agents in Foundry views (Agent Monitoring Dashboard, continuous evaluation), register them as external agents and stamp `gen_ai.agent.id` on spans (**PREVIEW**, stretch goal, [register external agent](https://learn.microsoft.com/azure/foundry/agents/how-to/register-external-agent)).

## 2. Spans and attributes

### 2.1 Spans (where they land)

| Span | Kind | App Insights table | Source |
|---|---|---|---|
| `POST /api/runs`, `GET /api/runs/{runId}/events` | server | `requests` | FastAPI instrumentation |
| `jagarupa.run` | internal | `dependencies` (type `InProc`) | our code, wraps the whole workflow |
| `workflow.run`, `executor.process <id>`, `edge_group.process`, `message.send` | internal | `dependencies` | MAF workflow |
| `invoke_agent <agent>`, `chat <model>`, `execute_tool <fn>` | internal / client | `dependencies` | MAF agents |
| `jagarupa.image.generate`, `jagarupa.image.edit` | client | `dependencies` | our `ImageProvider` adapters (Azure OpenAI Images, BFL, MAI) |
| `jagarupa.guardian`, `jagarupa.slop` | internal | `dependencies` | our code |
| `jagarupa.sse.stream` | internal | `dependencies` | one per SSE connection; replays from Cosmos `events` (partition `/runId`, TTL 7 days) |
| HTTP calls to `*.openai.azure.com`, `*.cognitiveservices.azure.com`, `*.search.windows.net`, `*.documents.azure.com`, `*.blob.core.windows.net` | client | `dependencies` (type `HTTP`) | httpx / Azure SDK instrumentation |
| `mcp.tool <name>` | server | `requests` (role `jr-mcp`) | MCP server |

Check once on day 0 which table each custom span lands in (span kind decides) and adjust the KQL; the queries below assume the table column above.

### 2.2 Attributes (`customDimensions`)

> **016: canonical names.** The single source of truth is the registry [`contracts/telemetry/telemetry-attributes.v1.yaml`](../../contracts/telemetry/telemetry-attributes.v1.yaml) (schema `telemetry-attributes.v1.schema.json`). Emitters set attributes only through `services/api/app/telemetry/` (api), `services/mcp` telemetry and `lib/telemetry/` (web); `scripts.lint_telemetry_attributes` fails a PR on an unknown or forbidden name. `jagarupa.tier` is forbidden (never an alias). Queries in the workbook, the alert rules and this doc use canonical names and may coalesce the deprecated aliases (right column) until **2026-11-15**, then the aliases are removed from queries (FR-042).

| Canonical attribute | On span | Example | Replaces (alias, coalesced until 2026-11-15) |
|---|---|---|---|
| `jagarupa.tenant` | `jr.*`, `mcp.*`, agent and chat spans | `t-umkm-busari` | `jagarupa.tenant_id`, `jagarupa.tenant.id` |
| `jagarupa.run` | `jr.*`, `mcp.*`, workflow and executor spans | `run_20260929_0142` | `jagarupa.run_id`, `jagarupa.run.id` |
| `jagarupa.run_kind` | `jr.run.*` | `campaign`, `campaign_replay`, `eval_baseline` | |
| `jagarupa.outcome` | `jr.*` (on `jr.run.execute`: run result) | `passed`, `needs_review`, `refused`, `cancelled`, `failed`, `error` | `jagarupa.loop.exit_reason` |
| `jagarupa.step` | `jr.campaign.*`, `executor.*` | `art_director`, `guardian`, `composer` | |
| `jagarupa.stage` | `jr.guardian.*`, `jr.rules.*`, `jr.image.*`, `jr.composer.*` | `precheck`, `in_loop`, `final` | |
| `jagarupa.engine` | `jr.image.*`, `jr.guardian.*`, `jr.campaign.*`, `jr.run.execute` | `gpt-image-2` (same value as `image.engine_id`) | |
| `jagarupa.loop` | campaign, guardian and image spans | `0`..`3` | `jagarupa.iteration` |
| `jagarupa.verdict` / `jagarupa.rule_ids` | `jr.guardian.*` | `pass` / `["CLM-HEALTH-01"]` | |
| `jagarupa.score` / `jagarupa.slop_score` / `jagarupa.escalated` | `jr.guardian.*` | `82` / `78` / `true` | `jagarupa.guardian.score`, `jagarupa.slop.score`, `jagarupa.judge.escalated` |
| `jagarupa.cost_usd` + `jagarupa.cost_source` | image, chat, guardian spans | `0.053` + `estimate` | `jagarupa.cost`, `jagarupa.cost_usd_est` |
| `jagarupa.cost_usd_total` | `jr.run.execute` | `0.141` | `jagarupa.cost_usd_est_total` |
| `jagarupa.latency_ms` | `jr.*` when it differs from the span duration | `18400` | `jagarupa.image.latency_ms` |
| `jagarupa.safety.blocked` / `.stage` / `.category` | any `jr.*` | `true` / `G4` / `sexual` | |
| `jagarupa.llm.deployment` / `jagarupa.usage.reasoning_tokens` | text model spans | `vision-judge` / `3000` | |
| `jagarupa.eval_run` / `jagarupa.golden_brief` | eval traffic only | `er-20261005-01` / `GB-03` | |
| `jagarupa.quota.wait_s`, `jagarupa.sse.close_reason` | image, chat, `jr.queue.wait` / `jr.sse.stream` | `12` / `server_rotate` | |
| `image.*` (005) | `jr.image.*` | `image.engine_id`, `image.deployment`, `image.throttled`, `image.safety_action`, `image.cost_usd_est` | `jagarupa.image.deployment` becomes `image.deployment` |
| `gen_ai.*` (OTel GenAI) | chat and agent spans | `gen_ai.request.model`, `gen_ai.request.reasoning_effort`, `gen_ai.usage.output_tokens` | |

Domain names frozen by other features (`jagarupa.mcp.*`, `jagarupa.rules.*`, `jagarupa.playbook.*`, `jagarupa.approval.*`, `jagarupa.audit.*`, `jagarupa.library.*`, `jagarupa.brandkit.*`, `jagarupa.plan`, `jagarupa.voice_brief`) are listed in the registry too. Span names moved to the `jr.*` family (`jr.run.admit`, `jr.run.execute`, `jr.image.generate`, `jr.guardian.*`); the `jagarupa.*` span names in section 2.1 are the 002 research draft.

**Eval traffic.** Spans of golden-set eval runs (tenant `t-jr-eval`) carry `jagarupa.eval_run` and `jagarupa.golden_brief`. Live metrics and alerts exclude them with `| where isempty(tostring(customDimensions["jagarupa.eval_run"]))` (`Properties` in the workspace tables), except the eval failure rule A21, the spend rules A14 and A22 (eval spend is real spend, capped by `EVAL_MAX_USD`) and the missing telemetry rule A23.

Never put image bytes, SAS URLs, phone numbers or brief text in attributes. Use asset ids and Blob paths only.

## 3. KQL queries (App Insights, `appi-jr-{env}`)

Workspace-based App Insights also exposes these as `AppRequests`, `AppDependencies` (column `Properties` instead of `customDimensions`) in `log-jr-{env}`. Illustrative; validate names on day 0.

**Q1. Run latency p50 / p95 (end to end, per run kind)**

```kusto
dependencies
| where timestamp > ago(24h) and name == "jr.run.execute"
| where isempty(tostring(customDimensions["jagarupa.eval_run"]))
| extend kind = tostring(customDimensions["jagarupa.run_kind"])
| summarize runs = count(), p50_s = percentile(duration, 50) / 1000.0,
            p95_s = percentile(duration, 95) / 1000.0 by kind, bin(timestamp, 1h)
| order by timestamp asc
```

**Q2. Guardian pass rate (first pass and final)**

```kusto
dependencies
| where timestamp > ago(24h) and name startswith "jr.guardian."
| where isempty(tostring(customDimensions["jagarupa.eval_run"]))
| extend run = coalesce(tostring(customDimensions["jagarupa.run"]), tostring(customDimensions["jagarupa.run_id"])),
         it = toint(coalesce(tostring(customDimensions["jagarupa.loop"]), tostring(customDimensions["jagarupa.iteration"]))),
         ok = iif(tostring(customDimensions["jagarupa.verdict"]) in ("pass", "post"), 1, 0)
| summarize first_pass = maxif(ok, it == 1), final_pass = max(ok), iters = max(it) by run
| summarize runs = count(), first_pass_rate = round(avg(first_pass), 2),
            final_pass_rate = round(avg(final_pass), 2), avg_iterations = round(avg(iters), 2)
```

Targets from [16 section 7](../research/technical/16-eval-and-observability.md#7-eval-plan): first pass >= 0.50, final >= 0.90, avg iterations <= 1.8.

**Q3. Iterations per run (histogram) and top failed criteria**

```kusto
dependencies
| where timestamp > ago(7d) and name == "jr.run.execute"
| extend run = coalesce(tostring(customDimensions["jagarupa.run"]), tostring(customDimensions["jagarupa.run_id"])),
         exit = coalesce(tostring(customDimensions["jagarupa.outcome"]), tostring(customDimensions["jagarupa.loop.exit_reason"]))
| join kind=leftouter (
    dependencies | where timestamp > ago(7d) and name startswith "jr.guardian."
    | extend run = coalesce(tostring(customDimensions["jagarupa.run"]), tostring(customDimensions["jagarupa.run_id"]))
    | summarize iters = max(toint(coalesce(tostring(customDimensions["jagarupa.loop"]), tostring(customDimensions["jagarupa.iteration"])))) by run
  ) on run
| summarize runs = count() by iters = coalesce(iters, 0), exit
| order by iters asc

// failed criteria
dependencies
| where timestamp > ago(7d) and name == "jagarupa.guardian"
| mv-expand c = todynamic(tostring(customDimensions["jagarupa.guardian.failed_criteria"]))
| summarize hits = count() by criterion = tostring(c) | top 10 by hits
```

**Q4. Slop score (final iteration per run)**

```kusto
dependencies
| where timestamp > ago(24h) and name startswith "jr.guardian."
| extend run = coalesce(tostring(customDimensions["jagarupa.run"]), tostring(customDimensions["jagarupa.run_id"])),
         it = toint(coalesce(tostring(customDimensions["jagarupa.loop"]), tostring(customDimensions["jagarupa.iteration"]))),
         score = coalesce(todouble(customDimensions["jagarupa.slop_score"]), todouble(customDimensions["jagarupa.slop.score"]))
| summarize arg_max(it, score) by run
| summarize runs = count(), avg_score = round(avg(score), 1), p10_score = round(percentile(score, 10), 1),
            below_pass = countif(score < 75), hard_fail = countif(score < 60)
```

Scale and gates from [20](../research/technical/20-anti-ai-slop.md): `slop_score` 0..100, higher is better; `< 60` fail, `60..74` refine, `>= 75` pass (uncalibrated placeholders, rubric `version` 0.1.0).

**Q5. 429 rate per model deployment (our client view)**

```kusto
dependencies
| where timestamp > ago(1h) and type == "HTTP"
| where target has_any ("openai.azure.com", "cognitiveservices.azure.com", "services.ai.azure.com")
| extend deployment = coalesce(
      tostring(customDimensions["image.deployment"]),
      tostring(customDimensions["jagarupa.image.deployment"]),   // alias, drop after 2026-11-15
      extract(@"/deployments/([^/?]+)", 1, data),
      tostring(customDimensions["gen_ai.request.model"]), "unknown")
| summarize calls = count(), throttled = countif(resultCode == "429") by deployment, bin(timestamp, 5m)
| extend rate_429_pct = round(100.0 * throttled / calls, 1)
| order by timestamp desc
```

v1 routes (`/openai/v1/...`) carry the deployment in the body, not the URL, hence the custom attribute first. The BFL (`/providers/blackforestlabs/...`) and MAI (`/mai/v1/...`) routes do not carry a deployment in the URL either; they rely on `image.deployment`.

**Q6. Cost per run and per tenant (estimate)**

```kusto
let fx_idr = 17900.0;   // USD to IDR, doc 05 / 07 assumption
dependencies
| where timestamp > ago(30d) and name == "jr.run.execute"
| extend tenant = coalesce(tostring(customDimensions["jagarupa.tenant"]), tostring(customDimensions["jagarupa.tenant_id"])),
         cost = coalesce(todouble(customDimensions["jagarupa.cost_usd_total"]), todouble(customDimensions["jagarupa.cost_usd_est_total"]))
| summarize runs = count(), avg_usd = round(avg(cost), 3), p95_usd = round(percentile(cost, 95), 3),
            total_usd = round(sum(cost), 2) by tenant
| extend avg_idr = round(avg_usd * fx_idr, 0)
| order by total_usd desc
```

Reconcile weekly against Cost Management (actual billing lags 8 to 72 hours, see [09](09-cost-and-teardown.md)).

**Q7. Safety blocks by gate and category**

```kusto
union dependencies, requests, traces
| where timestamp > ago(24h) and tostring(customDimensions["jagarupa.safety.blocked"]) == "true"
| summarize blocks = count() by stage = tostring(customDimensions["jagarupa.safety.stage"]),
                                category = tostring(customDimensions["jagarupa.safety.category"])
| order by blocks desc
```

Cross-check with the platform metric `RAIRejectedRequests` (Blocked Volume) on `ai-jr-eus2-*`, split by `ModelDeploymentName` and `Category` ([Azure OpenAI metrics](https://learn.microsoft.com/azure/foundry/openai/monitor-openai-reference#metrics)).

**Q8. SSE abnormal disconnect rate**

```kusto
dependencies
| where timestamp > ago(1h) and name == "jagarupa.sse.stream"
| extend reason = tostring(customDimensions["jagarupa.sse.close_reason"])
| summarize streams = count(), abnormal = countif(reason in ("client_gone", "error")) by bin(timestamp, 5m)
| extend abnormal_pct = round(100.0 * abnormal / streams, 1)
```

`server_rotate` (planned close at about 200 s) and `run_done` are healthy. A spike of streams ending near 240 s means the rotation logic broke (see [10](10-troubleshooting.md)).

**Q9. Container App restarts and probe failures (system logs)**

```kusto
ContainerAppSystemLogs_CL      // or ContainerAppSystemLogs if diagnostic settings use resource-specific tables
| where TimeGenerated > ago(6h)
| where Reason_s in ("BackOff", "ContainerTerminated", "ProbeFailed", "ContainerCrashing") or Log_s has "Failed"
| summarize events = count() by ContainerAppName_s, RevisionName_s, Reason_s
```

**Q10. Step latency breakdown (where time goes)**

```kusto
dependencies
| where timestamp > ago(24h) and name startswith "executor.process"
| extend step = tostring(customDimensions["jagarupa.step"])
| summarize p50_s = percentile(duration, 50) / 1000.0, p95_s = percentile(duration, 95) / 1000.0, n = count() by step
| order by p95_s desc
```

**Q11. Image latency per engine (`image.model`)**

```kusto
dependencies
| where timestamp > ago(24h) and isnotempty(customDimensions["image.model"])
| extend model = tostring(customDimensions["image.model"]), op = tostring(customDimensions["image.operation"]),
         quality = tostring(customDimensions["image.quality"])
| summarize calls = count(), p50_s = percentile(duration, 50) / 1000.0, p95_s = percentile(duration, 95) / 1000.0
            by model, op, quality
| order by model asc, op asc
```

**Q12. Image cost per engine (estimate)**

```kusto
dependencies
| where timestamp > ago(7d) and isnotempty(customDimensions["image.model"])
| extend model = tostring(customDimensions["image.model"]),
         run = coalesce(tostring(customDimensions["jagarupa.run"]), tostring(customDimensions["jagarupa.run_id"])),
         cost = todouble(customDimensions["image.cost_usd_est"])
| summarize images = count(), runs = dcount(run), image_usd = round(sum(cost), 3) by model
| extend usd_per_image = round(image_usd / images, 4), image_usd_per_run = round(image_usd / runs, 3)
| order by image_usd desc
```

Compare `image_usd_per_run` with the per-engine table in [09 section 3](09-cost-and-teardown.md) (planning values from [22 section 3.4](../research/technical/22-model-selection.md#34-per-run-cost-by-image-engine-umkm-default-pattern-2-low-drafts-1-medium-final-08-refine-edits-run-usd--image--0079-with-judge_escalation_modealways-image--about-0047-with-borderline)); replace the planning values once measured.

**Q13. Image 429s and fallbacks per engine**

```kusto
dependencies
| where timestamp > ago(1h) and isnotempty(customDimensions["image.model"])
| extend model = tostring(customDimensions["image.model"]),
         throttled = resultCode == "429" or tobool(customDimensions["image.throttled"]),
         fell_back_from = tostring(customDimensions["image.fallback_from"])
| summarize calls = count(), throttled = countif(throttled), fallbacks_in = countif(isnotempty(fell_back_from))
            by model, bin(timestamp, 5m)
| extend rate_429_pct = round(100.0 * throttled / calls, 1)
| order by timestamp desc
```

**Q14. Reasoning tokens and latency by effort and deployment**

```kusto
dependencies
| where timestamp > ago(24h) and isnotempty(customDimensions["gen_ai.request.reasoning_effort"])
| extend deployment = tostring(customDimensions["jagarupa.llm.deployment"]),
         effort = tostring(customDimensions["gen_ai.request.reasoning_effort"]),
         reasoning = toint(customDimensions["jagarupa.usage.reasoning_tokens"]),
         out_tok = toint(customDimensions["gen_ai.usage.output_tokens"])
| summarize calls = count(), avg_reasoning_tok = round(avg(reasoning), 0), p95_reasoning_tok = percentile(reasoning, 95),
            reasoning_share = round(1.0 * sum(reasoning) / sum(out_tok), 2),
            p50_s = percentile(duration, 50) / 1000.0, p95_s = percentile(duration, 95) / 1000.0,
            timeouts = countif(resultCode in ("408", "504") or success == false)
            by deployment, effort
| order by deployment asc
```

Planning value (09): about 3K reasoning tokens per call at Luna `xhigh` and Sol `high` (**UNVERIFIED**). Replace the 09 figures once `avg_reasoning_tok` is measured over a golden-set run. Any row with `effort == "max"`, or `xhigh` on a Sol deployment, is a config bug (C-27).

**Q15. Judge escalation rate and judge latency p95**

```kusto
let live = dependencies
| where timestamp > ago(24h)
| where isempty(tostring(customDimensions["jagarupa.eval_run"]));
let escalation = live
| where name startswith "jr.guardian."
| extend run = coalesce(tostring(customDimensions["jagarupa.run"]), tostring(customDimensions["jagarupa.run_id"])),
         escalated = toint(tobool(coalesce(tostring(customDimensions["jagarupa.escalated"]), tostring(customDimensions["jagarupa.judge.escalated"]))))
| summarize escalated = max(escalated) by run
| summarize runs = count(), escalation_rate = round(avg(escalated), 2);
let judge = live
| where tostring(customDimensions["jagarupa.llm.deployment"]) == "vision-judge"
| summarize judge_calls = count(), judge_p50_s = percentile(duration, 50) / 1000.0,
            judge_p95_s = percentile(duration, 95) / 1000.0;
escalation | extend k = 1 | join kind=leftouter (judge | extend k = 1) on k
| project runs, escalation_rate, judge_calls, judge_p50_s, judge_p95_s
```

Expect `escalation_rate` near 0.30 (borderline only, `JUDGE_BORDERLINE_MARGIN` 8). A rate well above 0.30 pushes cost toward the always-escalate figure in [09](09-cost-and-teardown.md).

## 4. Azure Monitor alerts

One action group `ag-jr-{env}` (**PROPOSED**; email to the builder, optional Teams webhook). Severity: 0 critical to 4 verbose. Metric names verified against the supported-metrics pages linked in section 9.

| # | Alert | Type, scope | Signal | Threshold / window | Sev | Action |
|---|---|---|---|---|---|---|
| A1 | Default image engine 429s | Log, `appi-jr-{env}` | Q13 filtered to `model == IMAGE_MODEL_DEFAULT` (`gpt-image-2`) | `throttled > 3` in 5 min | 2 | Runbook 7.6; UI shows `status.waiting_quota` or `image.engine_switched` |
| A2 | Chat / judge 429s | Log, `appi-jr-{env}` | Q5 for `chat`, `vision-judge`, `kb-model`, `embed` | `rate_429_pct > 10` over 15 min, min 20 calls | 3 | Runbook 7.4 (swap to `chat-fallback`) |
| A3 | Model 429s (platform view) | Metric, `ai-jr-eus2-*` | `ModelRequests` split by `ModelDeploymentName`, filter `StatusCode = 429` | Total > 5 in 5 min | 3 | Same as A1. **UNVERIFIED:** exact `StatusCode` dimension values; keep A1 as the primary |
| A4 | Content filter blocks spike | Metric, `ai-jr-eus2-*` | `RAIRejectedRequests` | Total > 10 in 15 min | 3 | Check Q7; Bahasa false positives, see [10](10-troubleshooting.md) |
| A5 | `api` down | Metric, `ca-jr-api` | `Replicas` | Min < 1 for 5 min | 1 | Runbook 7.3 (roll back) |
| A6 | Container App restarts | Metric, each `ca-jr-*` | `RestartCount` (cumulative per replica) split by `revisionName` | Max > 2 over 15 min | 2 | Q9, then roll back. Log fallback: Q9 events > 0 |
| A7 | `api` 5xx | Metric, `ca-jr-api` | `Requests` filter `statusCodeCategory = 5xx` | Total > 5 in 5 min | 2 | Transaction search by `operation_Id` |
| A8 | SSE abnormal disconnects | Log, `appi-jr-{env}` | Q8 | `abnormal_pct > 20` over 15 min, min 10 streams | 3 | [10](10-troubleshooting.md) "SSE drops at 240 s" |
| A9 | Run latency regression | Log, `appi-jr-{env}` | Q1 | p95 > 180 s over 1 h, min 5 runs | 3 | Q10 to find the slow step |
| A10 | Guardian quality regression | Log, `appi-jr-{env}` | Q2 | `final_pass_rate < 0.7` over 1 h, min 5 runs | 3 | Roll back prompt/image version |
| A11 | Cosmos RU throttling | Metric, `cosmos-jr-{env}` | `TotalRequests` filter `StatusCode = 429` | Total > 50 in 5 min | 3 | SDK retries 429 up to 9 times, so only sustained 429s matter ([Cosmos alerts](https://learn.microsoft.com/azure/cosmos-db/create-alerts)) |
| A12 | Search throttling | Metric, `srch-jr-*` | `ThrottledSearchQueriesPercentage` | Avg > 5% over 5 min | 2 | Runbook 7.1 (add replica), pause indexing |
| A13 | Budget | Cost Management budget on `RG-RnD-JagaRupa` | Actual 50/80/100%, forecast 100% | See [09 section 5](09-cost-and-teardown.md) | n/a | Email + `ag-jr-{env}` |
| A14 | Daily spend estimate (not built in 002; built by 016, section 4.1) | Log, `appi-jr-{env}` | `sum(jagarupa.cost_usd_total)` per day | > USD 30/day (`dev`, `demo`) | 2 | Budgets evaluate only once per day on lagging data; this is the fast signal |
| A15 | MCP unauthorized calls | Log, `appi-jr-{env}` | `requests \| where cloud_RoleName == "jr-mcp" and resultCode == "401"` | > 50 in 15 min | 3 | External ingress is internet-facing: check source IPs, rotate `mcp-api-key` (runbook 7.2) if it leaked |
| A16 | Per-engine image throttling | Log, `appi-jr-{env}` | Q13 split by `model` (one dimension per enabled engine) | `rate_429_pct > 20` over 10 min, min 5 calls, for any engine | 3 | Runbook 7.4 (image engine fallback); the engine RPMs differ (5 for `gpt-image-2` / `gpt-image-2.5-*`, 15 for FLUX.2-pro, 6 for MAI), so alert per engine, not on the total |
| A17 (002 draft; built by 016, section 4.1; id also used by 011) | Judge latency p95 | Log, `appi-jr-{env}` | Q15 `judge_p95_s` (spans with `jagarupa.llm.deployment == "vision-judge"`, effort `high`) | p95 > 45 s over 30 min, min 5 calls (**PROPOSED**; tune after S1) | 3 | Check Q14 for rising reasoning tokens and timeouts; [10](10-troubleshooting.md) "xhigh / high latency"; never raise Sol effort above `high` |
| A18 (002 draft; built by 016 with the fixed 6,000 threshold, section 4.1; id also used by 011) | Reasoning token spike | Log, `appi-jr-{env}` | Q14 `avg_reasoning_tok` per deployment | > 2x the 7-day baseline (or > 6,000 per call) over 1 h, min 10 calls | 3 | [10](10-troubleshooting.md) "Reasoning token cost spike"; check Q15 escalation rate and prompt versions |
| A17 (011, built) | MCP tool list drift | Log, `appi-jr-{env}` (`alert-jr-{env}-a17-mcp-tool-drift`) | `union traces, customEvents \| where cloud_RoleName == "jr-api" \| where name == "jagarupa.mcp.hash_drift" or message has "jagarupa.mcp.hash_drift"` (the api hashed the server's `tools/list` and it differs from `contracts/mcp/tools.sha256`) | > 0 in 15 min | 2 | Tool poisoning guard: the api stops using MCP tools and falls back in process. Compare the deployed `mcp` image with `contracts/mcp/`; redeploy `mcp` from `main`; if unexpected, rotate `mcp-api-key` and the tenant keys |
| A18 (011, built) | MCP fallback burst | Log, `appi-jr-{env}` (`alert-jr-{env}-a18-mcp-fallback`) | `union requests, dependencies \| where cloud_RoleName == "jr-api" \| where tostring(customDimensions["jagarupa.mcp.fallback"]) == "true"` | > 5 in 15 min | 3 | Runs still complete in process (SC-011). Check `ca-jr-mcp` health, its 401/429/5xx (A15), `mcp-api-key` on both apps and the `id-jr-mcp` token for the internal tool hop (`API_TOOL_CALLER_OIDS`) |

A15 to A18 CLI follow the A1 pattern with the query in the table (A16: one scheduled-query rule per enabled engine, filtered on `image.model`, is the simplest form).

### 4.1 Rules as data (feature 016)

Source: `infra/monitoring/alert-rules.yaml`. Each log rule's KQL ends with one numeric column `value`; the rule fires on `Maximum(value)` against the threshold. `alerts.bicep` replaces `{minSample}`, `{engine}` (per-engine rules) and `{budgetAmount}` (`JR_BUDGET_AMOUNT`). Resource names: `alert-jr-{env}-a<n>-<name>`; the 011 rules keep their names (`alert-jr-{env}-a17-mcp-tool-drift`, `alert-jr-{env}-a18-mcp-fallback`) next to the 016 A17 and A18. Aliases are coalesced until 2026-11-15 (FR-042); the rules test fails after that date while an alias remains.

| # | Rule | Signal | Threshold, window, min sample | Sev | Eval excluded | Runbook |
|---|---|---|---|---|---|---|
| A2 | `jr-chat-judge-429` | 429 percent per text deployment (`chat`, `vision-judge`, `kb-model`, `embed`), Q5 | > 10% over 15 min, min 20 calls | 3 | yes | 7.4 |
| A9 | `jr-run-latency-p95` | `jr.run.execute` p95 for `jagarupa.run_kind == "campaign"`, Q1 | > 180 s over 1 h, min 5 runs | 3 | yes | Q10 |
| A10 | `jr-guardian-final-pass` | share of runs whose `jr.guardian.*` span with `jagarupa.stage == "final"` has `jagarupa.verdict` pass, Q2 | < 0.7 over 1 h, min 5 runs | 3 | yes | 7.3 |
| A14 | `jr-spend-daily` | `sum(jagarupa.cost_usd_total)` on `jr.run.execute` | > USD 30 per day | 2 | no (real spend) | doc 09 |
| A16 | `jr-image-429-engine` (one per engine) | throttled percent of `jr.image.generate|edit` per `image.engine_id`, Q13 | > 20% over 10 min, min 5 calls | 3 | yes | 7.7 |
| A17 | `jr-judge-latency-p95` | `jagarupa.llm.deployment == "vision-judge"` p95, Q15 | > 45 s over 30 min, min 5 calls | 3 | yes | doc 10 |
| A18 | `jr-reasoning-spike` | max over deployments of avg `jagarupa.usage.reasoning_tokens`, Q14 | > 6,000 per call over 1 h, min 10 calls | 3 | yes | doc 10 |
| A19 | `jr-run-failure-rate` | failed percent of `jr.run.execute` (`jagarupa.outcome` in `failed`, `error`; `refused` and `cancelled` excluded) | > 20% over 1 h, min 5 runs | 2 | yes | doc 10 |
| A20 | `jr-safety-events` | spans with `jagarupa.safety.blocked == true` or `image.safety_action == "discard"`, Q7 | > 5 in 15 min | 2 | yes | doc 13 section 6 |
| A21 | `jr-eval-gate-failed` | `customEvents` `jr.eval.gate` with `result == "failed"` or `jr.eval.run` with `state == "failed"` | >= 1 in 15 min | 2 | no (watches eval) | 7.8 |
| A22 | `jr-spend-mtd` | 24 h estimated spend x 30 as a percent of `budgetAmount` (log alerts query at most 48 h, so month to date is projected; the budget A13 keeps the billed month to date) | > 80% | 2 | no (real spend) | doc 09 |
| A23 | `jr-telemetry-missing` | `jr.run.admit` > 0 and `jr.run.execute` = 0 | true over 30 min | 3 | no | section 1 |

Illustrative CLI (one of each kind):

```bash
RG=RG-RnD-JagaRupa; AG=$(az monitor action-group show -g $RG -n ag-jr-demo --query id -o tsv)

# A12 metric alert
az monitor metrics alert create -g $RG -n jr-demo-search-throttle \
  --scopes $(az search service show -g $RG -n srch-jr-demo-<token> --query id -o tsv) \
  --condition "avg ThrottledSearchQueriesPercentage > 5" \
  --window-size 5m --evaluation-frequency 1m --severity 2 --action $AG

# A11 metric alert with a dimension filter
az monitor metrics alert create -g $RG -n jr-demo-cosmos-429 \
  --scopes $(az cosmosdb show -g $RG -n cosmos-jr-demo --query id -o tsv) \
  --condition "total TotalRequests > 50 where StatusCode includes 429" \
  --window-size 5m --evaluation-frequency 1m --severity 3 --action $AG

# A1 log alert (scheduled query)
az monitor scheduled-query create -g $RG -n jr-demo-image-429 \
  --scopes $(az monitor app-insights component show -g $RG -a appi-jr-demo --query id -o tsv) \
  --condition "count 'Q' > 3" \
  --condition-query Q="dependencies | where resultCode == '429' and tostring(customDimensions['image.model']) == 'gpt-image-2'" \
  --window-size 5m --evaluation-frequency 5m --severity 2 --action-groups $AG
```

In Bicep, use `Microsoft.Insights/metricAlerts` and `Microsoft.Insights/scheduledQueryRules` (or AVM `avm/res/insights/metric-alert`, `avm/res/insights/scheduled-query-rule`) in `monitoring.bicep`; see [03](03-infrastructure-as-code.md).

## 5. Workbook and dashboard

Workbook `wb-jr-{env}` (**PROPOSED**) in `RG-RnD-JagaRupa`, data source `appi-jr-{env}`, time picker default 24 h (016: no tier parameter; eval traffic excluded; canonical names per section 2.2). The in-app `/dashboard` page ([16](../research/technical/16-eval-and-observability.md#demo-dashboard-small)) stays the stage view; the workbook is the operator view.
Workbook `wb-jr-{env}` (final in feature 013, contract `specs/013-brand-health-dashboard/contracts/workbook.md`) in `RG-RnD-JagaRupa`, data source `appi-jr-{env}` (classic `dependencies` / `requests` / `traces` tables with `customDimensions`). Parameters: `TimeRange` (default 24 h), `Tenant` (distinct tenant attribute values in range, default all) and `Engine` (distinct `image.engine_id`, falling back to `image.model`, default all). There is no tier parameter or tier attribute (one UMKM product, descope 2026-09-30); the Q1, Q6 and Q15 `tier` splits above are dropped in the workbook. `Tenant` filters every `jagarupa.*` tile; `Engine` filters the image engine tiles; Q5 is platform wide because raw HTTP spans carry no tenant.

Attribute access until 016 normalizes names: tenant is `coalesce(customDimensions["jagarupa.tenant_id"], customDimensions["jagarupa.tenant"], customDimensions["jagarupa.tenant.id"])` and the run id likewise from `jagarupa.run_id`, `jagarupa.run`, `jagarupa.run.id`, because features 001 to 011 used variants.

| Row | Tile | Query / metric | Visual |
|---|---|---|---|
| 1 | Runs, first-pass rate, final pass rate, avg iterations | Q2 | 4 big numbers |
| 1 | p50 / p95 run latency | Q1 | Line |
| 1 | Avg cost per run (USD, IDR at fx 17,900) | Q6 | 2 big numbers |
| 2 | Iterations histogram, exit reasons | Q3 | Bar + pie |
| 2 | Slop score trend | Q4 | Line with 60 and 75 reference lines |
| 2 | Step latency | Q10 | Bar |
| 3 | 429s per deployment | Q5 | Stacked area |
| 3 | Reasoning tokens and p95 latency by effort; judge escalation rate | Q14, Q15 | Grid + line |
| 3 | Image engines: p50/p95 latency, cost per image, 429 rate by `image.model` | Q11, Q12, Q13 | Grid + stacked area |
| 3 | Safety blocks by gate | Q7 | Table + bar |
| 3 | SSE abnormal disconnect % | Q8 | Line |
| 4 | Platform: `Replicas`, `RestartCount`, `Requests` 5xx (ca-jr-*) | Metrics | Metric charts |
| 4 | Platform: Cosmos `TotalRequests` by `StatusCode`, Search `ThrottledSearchQueriesPercentage`, AOAI `ModelRequests` by `StatusCode` | Metrics | Metric charts |
| 5 | Top 10 most expensive runs with link to end-to-end transaction (`operation_Id`) | Q6 variant | Grid |
| 3 | Reasoning tokens and p50 / p95 latency by deployment and effort; judge escalation rate (borderline only) and judge latency | Q14, Q15 | Grid + grid |
| 3 | Image engines: p50/p95 latency, cost per image, 429 rate and fallbacks per engine; 429s per engine over time | Q11, Q12, Q13 | Grid + stacked area |
| 3 | Safety blocks by stage and category | Q7 | Table |
| 3 | SSE abnormal close % | Q8 | Line |
| 4 | Platform: `Replicas`, `RestartCount`, `Requests` 5xx (`ca-jr-web`, `ca-jr-api`, `ca-jr-mcp`) | Metrics | Metric charts |
| 4 | Platform: Cosmos `TotalRequests` by `StatusCode` (429 = throttled), Search `ThrottledSearchQueriesPercentage`, AOAI `ModelRequests` by `StatusCode` | Metrics | Metric charts |
| 5 | Top 10 most expensive runs with a link to the end-to-end transaction (`itemId`, `operation_Id` shown) | Q6 variant | Grid |

The workbook JSON lives in `infra/monitoring/wb-jr.workbook.json` and is deployed by `infra/modules/ops/workbook.bicep` (`Microsoft.Insights/workbooks`), which substitutes the resource ids of `appi-jr-{env}`, the container apps, Cosmos, Search and the Foundry account, so every env gets the same view. CI lints it without Azure (`services/api/tests/contract/test_workbook.py`): the JSON parses, queries reference only `TimeRange`, `Tenant` and `Engine`, `customDimensions` keys stay under `jagarupa.*`, `image.*` and `gen_ai.*`, and no tile reads prompt, brief or URL fields.

### 5.1 In-app brand health and the operator view (feature 013)

The workbook is the telemetry view. Business numbers come from Cosmos through the api `health` slice, not from App Insights:

| Surface | Who | Source | Notes |
|---|---|---|---|
| Seller home card and `/app/health` "Kesehatan Brand" (plus `/app/health/rules/[ruleId]`) | Seller (own tenant only; demo read only) | `GET /api/v1/brand-health/*` (8 routes) over tenant-prefixed Cosmos queries on `runs`, `usage_ledger`, `approvals` and `audit`, plus the `eval_summary` document in the `_platform` partition of `tenants` | Cached in process for 300 s per tenant and filter set (single api replica). CSV, Excel and PDF exports are built in the browser and audited as `health.exported` |
| `/ops/health` (route group `app/(ops)`) | MII operators on `PLATFORM_OPS_ALLOWLIST` | `GET /api/v1/ops/brand-health/*` (3 routes) | Aggregates only across tenants (no content fields, no tenant ids accepted), engine quota usage and month-to-date cost against `services/api/config/ops_budget.yaml` (mirrors `budget-jr-{env}`). Cached 900 s. Every view is audited as `health.ops_viewed` and every refusal as `health.ops_refused` in the `_platform` partition. Links to this workbook through `OPS_WORKBOOK_URL` |

Operator access: the web sets `platformOps` in the signed session only at Entra ID sign-in when the user is on `PLATFORM_OPS_ALLOWLIST` (never for demo), and `internalFetch` adds `X-JR-Platform-Ops: 1` only for `/api/v1/ops/*`; the api dependency `require_platform_ops` re-checks the user id against its own copy of the list and refuses with `OPS_FORBIDDEN` otherwise. `OPS_WORKBOOK_URL` is derived in Bicep and verified by post-provision step `70-ops-workbook-url.py`.

Telemetry: each health section runs in a span `jr.health.<section>`, so slow sections show up in Q10-style latency queries (`dependencies | where name startswith "jr.health."`). The 008 pre-check refusal audit `rules.precheck_refused` makes refusals countable on the dashboard.

Live check on `dev` (manual `workflow_dispatch` of `.github/workflows/deploy.yml` and every merge to `main`, OIDC only): step "Brand health live check (013)" runs `uv run python -m scripts.health_live_check` in `services/api`, which compares dashboard values with direct Cosmos queries for `t-umkm-busari` and a second test seller tenant and measures page timings; it starts no image runs.

## 6. Foundry-side operations

- **Evaluations:** run the golden set (10 briefs) before every demo and after prompt changes; the Foundry evaluation reads `results.jsonl` produced by `run_golden.py` ([16 section 7](../research/technical/16-eval-and-observability.md#7-eval-plan)). Store the eval `report_url` next to the git SHA in the release notes.
- **Guardrail changes** (`jr-guardrail`, blocklists `jr-id-terms`, `jr-brand-banned`) are data changes: record who changed what in `audit` (Cosmos) and re-run the S6 prompt set from [18](../research/technical/18-risks-and-spikes.md#3-day-0-spikes).
- **Continuous evaluation and Agent Monitoring Dashboard** are **PREVIEW**; enable only if external agent registration works in under 30 minutes.

## 7. Runbooks

Common variables: `RG=RG-RnD-JagaRupa`; revision mode is **single** for all three apps ([05](05-deployment-runbook.md)). Any change to a Container App template (image, env var, CPU/memory, scale) creates a **new revision**, and for `ca-jr-api` (min 1 / max 1, in-memory run registry) that **drops in-flight runs**. Do it between runs, never during a demo. Persisted events in Cosmos `events` stay replayable.

### 7.1 Scale up

| Component | How | Command |
|---|---|---|
| `ca-jr-web`, `ca-jr-mcp` | Horizontal (stateless) | `az containerapp update -g $RG -n ca-jr-web --min-replicas 1 --max-replicas 5` |
| `ca-jr-api` | **Vertical only** while the run registry is in memory (max 1 is a 00 rule) | `az containerapp update -g $RG -n ca-jr-api --cpu 2 --memory 4Gi` (Consumption allows up to 4 vCPU / 8 Gi) |
| `ca-jr-api` horizontal | Needs the pilot "queue + worker" pattern ([17 section 2](../research/technical/17-platform-and-deploy.md#2-sse-and-long-running-image-jobs)); change 00 first | n/a |
| `image-gpt2` throughput | Default quota is 5 to 9 requests/min depending on the Learn page; plan for 5 (00). Request quota ([02 section 5.4](02-prerequisites-and-subscription.md#54-request-an-increase)), then raise deployment capacity (`JR_IMAGE_GPT2_CAPACITY`). `gpt-image-2.5-*` stays at 5 RPM at every tier; spread load across engines instead | `az cognitiveservices account deployment create -g $RG -n ai-jr-eus2-<token> --deployment-name image-gpt2 --model-name gpt-image-2 --model-version 2026-04-21 --model-format OpenAI --sku-name GlobalStandard --sku-capacity <new>` (same command updates capacity); then update `IMAGE_RATE_LIMITS_RPM` |
| AI Search | Add a replica (Basic: up to 3) | `az search service update -g $RG -n srch-jr-{env}-<token> --replica-count 2` |
| Cosmos serverless | No knob (serverless bursts per container); if A11 fires constantly, move to provisioned autoscale (00 change) | n/a |

Verify: `az containerapp show -g $RG -n ca-jr-api --query "properties.latestReadyRevisionName"`, then `curl -fsS $SERVICE_API_URI/readyz`.

### 7.2 Rotate the MCP API key

Source of truth: [04 section 7](04-identity-rbac-config-secrets.md#7-secret-and-credential-rotation). Summary with commands:

```bash
KV=kv-jr-{env}-<token5>
OLD=$(az keyvault secret show --vault-name $KV -n mcp-api-key --query value -o tsv | cut -d, -f1)
NEW=$(openssl rand -hex 32)
az keyvault secret set --vault-name $KV -n mcp-api-key --value "$NEW,$OLD"      # 1. dual-key window
for APP in ca-jr-mcp ca-jr-api; do                                              # 2. pick up now (else within 30 min)
  REV=$(az containerapp show -g $RG -n $APP --query properties.latestRevisionName -o tsv)
  az containerapp revision restart -g $RG -n $APP --revision $REV
done
./scripts/postprovision.sh --only foundry-connections                           # 3. update Foundry connection jr-mcp
az keyvault secret set --vault-name $KV -n mcp-api-key --value "$NEW"           # 4. close the window
azd env set JR_MCP_API_KEY "$NEW"                                               # 5. avoid rollback on next provision
```

Since 011 step 3 is gone: the Foundry connection `jr-mcp` carries the tenant key `mcp-key-t-umkm-busari`, not `mcp-api-key`. Rotate tenant keys with `infra/scripts/mcp-tenant-key.sh rotate <tenantId>` (24 hour `new,old` window, then `cleanup <tenantId>`; rotating `t-umkm-busari` also refreshes the connection), see [04 section 7](04-identity-rbac-config-secrets.md#7-secret-and-credential-rotation).

Verify: MCP call without key returns 401; call from `api` and from the Foundry prompt agent succeed. Restarting `ca-jr-api` drops in-flight runs (see top of section 7). The script flag name is illustrative; use the hook defined in [03 section 7](03-infrastructure-as-code.md#7-what-is-not-in-bicep-and-which-hook-creates-it).

### 7.3 Roll back a revision

Single revision mode keeps only the latest revision active, so rollback = redeploy the previous image ([05, rollback](05-deployment-runbook.md)):

```bash
az acr repository show-tags -n crjr{env}<token> --repository <api-image> --orderby time_desc -o tsv | head -3
azd deploy api --from-package crjr{env}<token>.azurecr.io/<api-image>:<previous-tag>
# or, without azd:
az containerapp update -g $RG -n ca-jr-api --image crjr{env}<token>.azurecr.io/<api-image>:<previous-tag>
```

Optional for `web` and `mcp` (stateless): switch to multiple revision mode for blue/green and instant rollback:

```bash
az containerapp revision set-mode -g $RG -n ca-jr-web --mode multiple
az containerapp revision list -g $RG -n ca-jr-web -o table
az containerapp revision activate -g $RG -n ca-jr-web --revision <old-rev>
az containerapp ingress traffic set -g $RG -n ca-jr-web --revision-weight <old-rev>=100 latest=0
```

Do **not** use multiple mode for `ca-jr-api`: two active revisions means two replicas with separate in-memory run registries, and SSE reconnects can land on the wrong one. Inactive revisions are free; Container Apps keeps up to 100 ([revisions](https://learn.microsoft.com/azure/container-apps/revisions), [traffic splitting](https://learn.microsoft.com/azure/container-apps/traffic-splitting)).

Verify: A5/A7 clear, `/readyz?deep=true` ok, one low-quality smoke run ([07](07-verification-and-smoke-tests.md)).

### 7.4 Model deployment swap: `chat` to `chat-fallback`

Trigger: A2 fires for `chat`, `gpt-6-luna` degraded, or a model-specific regression. `chat-fallback` (`gpt-6-sol`, Global Standard, own TPM allocation and a separate quota pool from Luna) already exists with `jr-guardrail` attached (00).

1. Preferred: the app falls back automatically per call on 429 (after `retry-after`) or 5xx. The manual swap is for sustained problems.
2. Swap between runs:
   ```bash
   az containerapp update -g $RG -n ca-jr-api --set-env-vars AOAI_DEPLOYMENT_CHAT=chat-fallback
   ```
3. Both models are GPT-6 reasoning models with the same feature surface, so the call shape does not change; keep `reasoning_effort` explicit: while `chat` points at `chat-fallback` the api uses `FALLBACK_REASONING_EFFORT=high` (Sol ceiling, 00), never `CHAT_REASONING_EFFORT=xhigh`, which the config validation would reject for Sol. Sol costs about 20x Luna per token, so watch A14 and A18 during a swap (see [09](09-cost-and-teardown.md)). Do not send `temperature` to either ([22 section 1.2](../research/technical/22-model-selection.md#12-features-identical-across-the-three)). If `vision-judge` is the one degraded, the per-call fallback is `chat` (Luna, always `xhigh`) with `judge.degraded=true` on the run.
4. Foundry IQ: `kb-umkm-playbook` uses `kb-model` (`gpt-5.6-luna`) as its KB model, not `chat`, because Foundry IQ does not support GPT-6 (00). A `chat` swap does not touch the KB. If `kb-model` itself is broken, switch retrieval to `minimal` effort, which needs no LLM ([11](../research/technical/11-foundry-iq.md)); do not point the KB at `chat` or `chat-fallback`.
5. If the whole GPT-6 family is blocked (quota tier gating or incident), the out-of-family emergency option is to redeploy `chat` / `chat-fallback` with `gpt-5.6-luna` / `gpt-5.6-sol` under the same deployment names ([22 section 2.1](../research/technical/22-model-selection.md#21-mapping)); code is unchanged because deployments are addressed by name.
6. Revert: `--set-env-vars AOAI_DEPLOYMENT_CHAT=chat` once A2 is clear for 30 minutes.

**Image engine fallback (A1, A16).** Images are not swapped by a single deployment variable any more: the user picks an engine per run and the api walks `IMAGE_MODEL_FALLBACK_ORDER` (default `gpt-image-2,gpt-image-2.5-flare,FLUX.2-pro,MAI-Image-2.6-Flash`, filtered by `IMAGE_MODELS_ENABLED` and the tenant allowlist) when `IMAGE_AUTO_FALLBACK=true`, emitting `image.engine_switched` on the SSE stream and `image.fallback_from` on the span.

1. Preferred: automatic per call (per-engine limiter honors `retry-after`, 2 retries, then the next engine in the order).
2. Sustained throttling or errors on one engine: change the default and the order between runs, for example
   ```bash
   az containerapp update -g $RG -n ca-jr-api --set-env-vars \
     IMAGE_MODEL_DEFAULT=gpt-image-2.5-flare \
     IMAGE_MODEL_FALLBACK_ORDER=gpt-image-2.5-flare,FLUX.2-pro,gpt-image-2
   ```
   or remove the engine from `IMAGE_MODELS_ENABLED` so it disappears from the picker.
3. Engine specifics: `FLUX.2-pro` has no built-in content filter, so it is only valid in the order while the Content Safety image check is healthy (A4, Q7); `MAI-Image-2.6-Flash` is **PREVIEW**, lives on `ai-jr-eus-*` (East US, `IMAGE_ENDPOINTS`) and needs `IMAGE_ALLOW_PREVIEW_MODELS=true` and `jr-guardrail` replicated there (00); `gpt-image-1.5` (`image-gpt15`) is ACCESS and retires 2026-12-16. Engines without mask or reference support switch the workflow to the composite path automatically ([22 section 4.3](../research/technical/22-model-selection.md#43-how-the-workflow-adapts-to-capabilities)).
4. Revert `IMAGE_MODEL_DEFAULT=gpt-image-2` and the default order once A1 / A16 are clear for 30 minutes.

Do not swap `vision-judge` mid-event without re-running the golden set: Guardian scores are not comparable across models.

### 7.5 Regional outage fallbacks (per [21 section 10](../research/technical/21-region-placement.md#10-fallbacks))

Check [Azure status](https://azure.status.microsoft/) and Service Health for the region first. `indonesiacentral` has **no paired region** ([regions list](https://learn.microsoft.com/azure/reliability/regions-list)).

| Region down | Impact | Hackathon action (minutes) | Pilot action |
|---|---|---|---|
| `eastus2` (`ai-jr-eus2-*`: all models, guardrails, Content Safety, Foundry project) | No generation, no Guardian, no copy | Switch demo to cached replay ([05](05-deployment-runbook.md)); image engine `MAI-Image-2.6-Flash` (`image-mai` on `ai-jr-eus-*`, `eastus`, **PREVIEW**) only if deployed with `JR_DEPLOY_IMAGE_MAI=true`, preview allowed and guardrail replicated; text roles have no in-region fallback | Pre-provision a standby AIServices account (e.g. `swedencentral`, tier 3) with the same deployment names and guardrail; flip `AZURE_OPENAI_ENDPOINT` / `AZURE_AI_ENDPOINT`. Needs a 00 change. Global Standard already routes inference globally, but the resource endpoint is regional |
| `eastus` (`ai-jr-eus-*`: Vision embeddings, Read OCR) | No image vectors, no OCR diff (Slop SLP-C07) | Feature flag `VISION_ENABLED=false`: skip image vectors (optional field), use `vision-judge` for text-in-image checks (less deterministic) | `visionLocation=swedencentral` redeploy (doc 21) |
| `southeastasia` (`srch-jr-*`: `assets-idx`, `kb-umkm-playbook`) | No asset search, no Foundry IQ | Serve brand rules from the cached `BrandContext` in Cosmos `brandkits`/`brands`; disable "find similar" in UI | Needs user approval for another region (for example Central US; Search moved from Sweden Central to Southeast Asia on 2026-09-30); re-index from Blob `library`/`assets` + Cosmos `assets` |
| `indonesiacentral` (apps, data, monitoring) | Whole product down | Fallback video | Redeploy app tier with `appLocation=eastus2` (doc 21 section 10, first row); Blob ZRS and Cosmos backups are residency-restricted to Indonesia, so data restore waits for region recovery. Document this RPO/RTO stance in [11](11-security-hardening-for-pilot.md) |

### 7.6 Quota exhaustion during the demo

Context: `gpt-image-2` default quota is 5 to 9 requests/min (plan for 5, 00); one UMKM run makes about 3 to 4 image calls, so two parallel runs can saturate it. Each engine has its own quota (`gpt-image-2.5-*` 5 RPM, FLUX.2-pro 15, MAI 6 at Tier 1). Signals: A1, A16, SSE `status.waiting_quota` or `image.engine_switched`, `jagarupa.quota.wait_s` rising, Q13 `rate_429_pct` > 0 on `gpt-image-2`.

| Step | Action | Time |
|---|---|---|
| 1 | Presenter switches to the cached replay run (`$SERVICE_WEB_URI/runs/<heroRunId>?replay=1`, [05 cached fallback](05-deployment-runbook.md)) | 0 min |
| 2 | Stop every other consumer of `image-gpt2` (and the other enabled engines) on the same subscription and region: golden-set evals, dev runs, other envs (`dev` and `demo` share the regional quota) | 1 min |
| 3 | Lower pressure: set `IMAGE_QUALITY_DRAFT=low`, `IMAGE_MAX_CONCURRENCY=1`, lower the `IMAGE_RATE_LIMITS_RPM` entry of the throttled engine, single channel (env vars **PROPOSED**, add to [04](04-identity-rbac-config-secrets.md)); new revision, so only between runs | 2 min |
| 4 | Confirm `IMAGE_AUTO_FALLBACK=true` and that `IMAGE_MODEL_FALLBACK_ORDER` lists the other deployed engines (`gpt-image-2.5-flare`, `FLUX.2-pro`, then `MAI-Image-2.6-Flash` if preview is allowed); or pick a different engine in the UI for the next run ([7.4](#74-model-deployment-swap-chat-to-chat-fallback)); each engine has its own quota | 2 min |
| 5 | Check the quota view: `az cognitiveservices usage list -l eastus2 -o table` (names like `OpenAI.GlobalStandard.gpt-image-2`; FLUX and gpt-image-2.5 rows too) and `-l eastus` for MAI | 1 min |
| 6 | After the demo: file or chase the quota increase ([02 section 5.4](02-prerequisites-and-subscription.md#54-request-an-increase)); add a second `image-gpt2` deployment only if 00 is updated | later |

Prevention (T-60 min, [05](05-deployment-runbook.md)): no evals against `demo`, warm-up run done, `IMAGE_MAX_CONCURRENCY=2`, confirm `retry-after` handling and that 429 waits are not counted as refine loops ([13 section 6](../research/technical/13-guardrails-and-safety.md#6-handling-blocks-gracefully-in-the-flow)).

### 7.7 Per-engine throttling and fallback (feature 005)

Signals: `status.waiting_quota` events whose `resource` is an engine id, `image.engine_switched` in run timelines, spans `jr.image.wait` with a rising `image.wait_ms`, and `image.throttled = true` on `jr.image.generate|edit`.

```kusto
// Per-engine throttling and wait (last 1 h, 5 min bins); alert when throttled_pct > 20 for 15 min
dependencies
| where timestamp > ago(1h) and name in ("jr.image.generate", "jr.image.edit", "jr.image.wait")
| extend engine = tostring(customDimensions["jagarupa.engine"]),
         throttled = tobool(customDimensions["image.throttled"]),
         wait_ms = toint(customDimensions["image.wait_ms"])
| summarize ops = countif(name != "jr.image.wait"), throttled_ops = countif(throttled),
            p95_wait_ms = percentile(wait_ms, 95) by engine, bin(timestamp, 5m)
| extend throttled_pct = iff(ops == 0, 0.0, 100.0 * throttled_ops / ops)
```

Runbook:

1. Check the engine pace: `IMAGE_RATE_LIMITS_RPM` (JSON map from azd) must not exceed the deployment quota (`az cognitiveservices usage list -l eastus2 -o table`, `-l eastus` for MAI).
2. Confirm `IMAGE_AUTO_FALLBACK=true` and that `IMAGE_MODEL_FALLBACK_ORDER` lists deployed engines after the throttled one; tenants with fallback consent switch once per run (sticky) and see `image.engine_switched`.
3. Without consent, runs wait up to 180 s per operation, then fail `IMAGE_QUOTA_EXHAUSTED` with a full refund; tell sellers to pick another engine or retry later.
4. For a longer outage, remove the engine from `IMAGE_MODELS_ENABLED` (availability becomes `not_deployed`, so it is neither selectable nor a fallback target) or set its rpm to 0 (`no_quota`).

### 7.8 Eval gate failed (feature 016, A21)

1. Open the operator area `/ops/eval` (allowlisted operators only, `PLATFORM_OPS_ALLOWLIST`) and read the gate `eg-<sha>` and the failing must-refuse briefs; each result links to its run trace (`/ops/traces/<runId>`).
2. A failed post-deploy gate also fails `deploy.yml` (step "Eval gate", 20 minutes max). Roll back the api revision (7.3) or fix the rules pack or G1 term list, then redeploy.
3. Drill: `EVAL_GATE_DRILL=true` (dev only) marks one result failed without publishing a summary; see `specs/016-eval-and-observability/quickstart.md` section 6.

## 8. Open issues and inconsistencies

- **UNVERIFIED:** Foundry project (`eastus2`) to App Insights (`indonesiacentral`) tracing connection; fallback `appi-jr-{env}-eus2` would be a new resource not in 00.
- **UNVERIFIED:** `StatusCode` dimension values on `ModelRequests` / `AzureOpenAIRequests` (docs list categories such as successful / client errors for one of them); A1 (our telemetry) is the primary 429 alert.
- **PROPOSED names** not in 00: `ag-jr-{env}`, `wb-jr-{env}`, `appi-jr-{env}-eus2`, env vars `IMAGE_QUALITY_DRAFT`, `IMAGE_MAX_CONCURRENCY`, `VISION_ENABLED`. Image engine settings (`IMAGE_MODEL_DEFAULT`, `IMAGE_MODEL_FALLBACK_ORDER`, `IMAGE_RATE_LIMITS_RPM`, ...) come from 00 and [22 section 5.2](../research/technical/22-model-selection.md#52-app-settings-for-ca-jr-api-extends-04).
- **UNVERIFIED:** whether MAF emits `gen_ai.request.reasoning_effort` and reasoning token usage on its `chat` spans; our model client wrapper sets them (and `jagarupa.llm.deployment`, `jagarupa.usage.reasoning_tokens`) explicitly until confirmed. The about 3K reasoning tokens per call planning value in [09](09-cost-and-teardown.md) is also **UNVERIFIED** (Q14 measures it).
- **UNVERIFIED:** `image.*` attribute names are our own convention ([22 section 4.5](../research/technical/22-model-selection.md#45-rate-limiting-quota-cost-display-telemetry)), not OTel GenAI semantic conventions; the AOAI platform metric `ModelDeploymentName` split covers `ai-jr-eus2-*` engines only, so MAI on `ai-jr-eus-*` needs its own metric scope.
- CI/CD deploys (identity `sp-jr-gh-{env}`) are covered in [06](06-cicd-github-actions.md); a pipeline run creates a new `ca-jr-api` revision, so gate `demo` deploys the same way as manual ones (section 7).

## 9. Sources

- Set up tracing in Microsoft Foundry: https://learn.microsoft.com/azure/foundry/observability/how-to/trace-agent-setup
- Entra auth for Foundry trace ingestion (preview): https://learn.microsoft.com/azure/foundry/observability/how-to/trace-ingestion-entra-authentication
- Configure tracing for AI agent frameworks (preview): https://learn.microsoft.com/azure/foundry/observability/how-to/trace-agent-framework
- Register external agents (preview): https://learn.microsoft.com/azure/foundry/agents/how-to/register-external-agent
- Agent Framework observability: https://learn.microsoft.com/agent-framework/agents/observability
- Agent Framework workflow observability: https://learn.microsoft.com/agent-framework/workflows/observability
- Azure Monitor OpenTelemetry for Python: https://learn.microsoft.com/python/api/overview/azure/monitor-opentelemetry-readme
- Azure OpenAI monitoring data reference: https://learn.microsoft.com/azure/foundry/openai/monitor-openai-reference
- Container Apps metrics: https://learn.microsoft.com/azure/container-apps/metrics ; alerts: https://learn.microsoft.com/azure/container-apps/alerts
- Supported metrics Microsoft.App/containerapps: https://learn.microsoft.com/azure/azure-monitor/reference/supported-metrics/microsoft-app-containerapps-metrics
- Cosmos DB alerts (429): https://learn.microsoft.com/azure/cosmos-db/create-alerts ; normalized RU: https://learn.microsoft.com/azure/cosmos-db/monitor-normalized-request-units
- Monitor Azure AI Search (alerts): https://learn.microsoft.com/azure/search/monitor-azure-cognitive-search ; metrics: https://learn.microsoft.com/azure/search/monitor-azure-cognitive-search-data-reference
- Container Apps revisions: https://learn.microsoft.com/azure/container-apps/revisions ; traffic splitting: https://learn.microsoft.com/azure/container-apps/traffic-splitting
- Manage secrets (Key Vault references): https://learn.microsoft.com/azure/container-apps/manage-secrets
- Foundry MCP tool (100 s timeout, schema errors): https://learn.microsoft.com/azure/foundry/agents/how-to/tools/model-context-protocol
- Azure regions list: https://learn.microsoft.com/azure/reliability/regions-list
