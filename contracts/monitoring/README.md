# Alert rule catalog (016)

Data file: `infra/monitoring/alert-rules.yaml` (schema [alert-rules.v1.schema.json](alert-rules.v1.schema.json)), deployed by `infra/modules/ops/alerts.bicep` to action group `ag-jr-dev`. Queries use canonical attributes (see [telemetry-attributes.v1.yaml](../telemetry/telemetry-attributes.v1.yaml)); rules with `excludeEval: true` add `| where isempty(tostring(customDimensions["jagarupa.eval_run"]))`. Until 2026-11-15 queries coalesce deprecated aliases. No tier anywhere. Runbooks: doc 08 section 7.

| Id | Name | Kind, scope | Signal | Threshold, window, min sample | Sev | Runbook | Origin |
|---|---|---|---|---|---|---|---|
| A1 | jr-image-429-default | log, appi | image spans throttled for `IMAGE_MODEL_DEFAULT` | > 3 in 5 min | 2 | 7.6 | 002 (unchanged) |
| A2 | jr-chat-judge-429 | log, appi | HTTP 429 share per deployment `chat`, `vision-judge`, `kb-model`, `embed` (doc 08 Q5) | > 10% over 15 min, min 20 calls | 3 | 7.4 | 016 |
| A4 | jr-guardrail-rejections | metric, ai-eus2 | `RAIRejectedRequests` | > 10 in 15 min | 3 | doc 10 | 002 (unchanged) |
| A5 | jr-api-replicas | metric, ca-api | `Replicas` min | < 1 for 5 min | 1 | 7.3 | 002 (unchanged) |
| A6 | jr-restarts | metric, ca-all | `RestartCount` | > 2 in 15 min | 2 | 7.3 | 002 (unchanged) |
| A7 | jr-api-5xx | metric, ca-api | `Requests` 5xx | > 5 in 5 min | 2 | doc 10 | 002 (unchanged) |
| A9 | jr-run-latency-p95 | log, appi | `jr.run.execute` duration p95 (kind campaign) | > 180 s over 1 h, min 5 runs | 3 | doc 08 Q10 | 016 |
| A10 | jr-guardian-final-pass | log, appi | final gate pass share per run (`jagarupa.stage == "final"`, `jagarupa.verdict`) | < 0.7 over 1 h, min 5 runs | 3 | roll back prompt or calibration | 016 |
| A14 | jr-spend-daily | log, appi | `sum(jagarupa.cost_usd_total)` per day | > USD 30 per day | 2 | doc 09 | 016 |
| A15 | jr-mcp-401 | log, appi | `requests` role `jr-mcp` result 401 | > 50 in 15 min | 3 | 7.2 | 002 (unchanged) |
| A16 | jr-image-429-<engine> | log, appi, perEngine | throttled share per `image.engine_id` (doc 08 Q13) | > 20% over 10 min, min 5 calls | 3 | 7.4 | 016 |
| A17 | jr-judge-latency-p95 | log, appi | `jagarupa.llm.deployment == "vision-judge"` duration p95 | > 45 s over 30 min, min 5 calls | 3 | doc 10 | 016 |
| A18 | jr-reasoning-spike | log, appi | avg `jagarupa.usage.reasoning_tokens` per deployment | > 6,000 per call over 1 h, min 10 calls | 3 | doc 10 | 016 |
| A19 | jr-run-failure-rate | log, appi | share of `jr.run.execute` with `jagarupa.outcome in ("failed","error")` (refused and cancelled excluded) | > 20% over 1 h, min 5 runs | 2 | doc 10 | 016 |
| A20 | jr-safety-events | log, appi | count of spans with `jagarupa.safety.blocked == true` or `image.safety_action == "discard"` | > 5 in 15 min | 2 | doc 13 section 6 | 016 |
| A21 | jr-eval-gate-failed | log, appi | `customEvents` `jr.eval.gate` with `result == "failed"` or `jr.eval.run` with `state == "failed"` | >= 1 in 15 min | 2 | quickstart 016 section 6 | 016 |
| A22 | jr-spend-mtd | log, appi | month-to-date `sum(jagarupa.cost_usd_total)` versus `budgetAmount` pro rata | > 80% of budget | 2 | doc 09 | 016 |
| A23 | jr-telemetry-missing | log, appi | `jr.run.admit` > 0 and `jr.run.execute` = 0 in 30 min | condition true | 3 | doc 08 section 1 | 016 |
| A13 | budget-jr-dev | budget | actual 50/80/100%, forecast 100% | monthly | n/a | doc 09 | 002 (unchanged, not in YAML) |

`perEngine` rules are expanded by Bicep into one scheduled query per engine in `IMAGE_MODELS_ENABLED`.
