# Frozen contracts

Repo-level contracts consumed by CI on every pull request (no Azure needed). Source of truth for
their first version: `specs/001-platform-foundation/contracts/`.

| Path | What | CI check |
|---|---|---|
| `openapi/api.snapshot.json` | api surface, generated from FastAPI (`cd services/api && uv run python -m scripts.export_openapi`) | `services/api/tests/contract/test_openapi_snapshot.py` diffs live vs committed |
| `events/run-event.v1.schema.json` | SSE run event envelope v1 and core event payloads | `services/api/tests/contract/test_event_schema.py` validates examples and self-test events |
| `events/examples/*.json` | one valid example per event type (006 adds the campaign types plus `run.succeeded.campaign` and `guardrail.blocked.g3`) | validated against the schema |
| `images/*.schema.json` + `images/examples/` | 005 image engine contracts: capabilities, generation record, provenance summary, parity report | `services/api/tests/contract/test_image_schemas.py`, `test_capabilities_registry.py`; flat lint in `scripts/lint-mcp-schemas.mjs` |
| `campaign/*.schema.json` + `campaign/examples/` | 006 campaign engine contracts: brief, structured brief, shot spec, guardian verdict, campaign result (terminal `data.result` of kinds `campaign` and `campaign_replay`), replay chunk | `services/api/tests/contract/test_campaign_schemas.py`, `test_campaign_models.py`; flat lint in `scripts/lint-mcp-schemas.mjs` |
| `planner/*.schema.json` + `planner/examples/` + `planner/patches/` | 014 campaign planner: moment calendar, calendar view, plan, estimate, series check, settings, custom moment; notification and audit patches for 010 | `services/api/tests/contract/test_planner_contracts.py`, `test_moment_calendar_data.py`, `test_notification_audit_patch_014.py`; flat lint |
| `eval/*.schema.json` + `eval/examples/` | 016 evaluation contracts: golden set (YAML excerpt validated per brief), eval run, eval result, independent judgment, eval gate, preference study, rater invite, rating, calibration set, red-team report; `eval/patches/` holds 016 patches for 010 and 013 contracts not merged yet | `services/api/tests/contract/eval/test_eval_contracts.py` |
| `health/eval-summary.v1.schema.json` + `health/examples/` | eval summary published by 016 and read by 013: 013 frozen 1.0 merged with the 016 1.1 optional properties (1.0 and 1.1 examples both validate) | `services/api/tests/contract/eval/test_eval_contracts.py` |
| `telemetry/telemetry-attributes.v1.{yaml,schema.json}` | 016 canonical telemetry attribute registry: names, deprecated aliases, forbidden names and fragments | `test_eval_contracts.py` (registry validates, names unique, no forbidden names) |
| `monitoring/alert-rules.v1.schema.json` + `README.md` | 016 alert rule schema and catalog (data in `infra/monitoring/alert-rules.yaml`) | `test_eval_contracts.py` (schema valid and flat) |
| `mcp/**/*.json` | MCP tool schemas (none yet) | `node scripts/lint-mcp-schemas.mjs` fails on `anyOf`, `oneOf`, `allOf` |

Evolution rules:

- Event and MCP tool schemas are flat: no `anyOf`, `oneOf` or `allOf`. Type-dependent payloads use a nested `if/then/else` chain on `type`.
- Adding an event type is additive within `v: 1`: one enum entry, one `if/then` block, one example. Removing or changing a field requires `v: 2`.
- The OpenAPI snapshot is regenerated deliberately and committed with the change that alters the api; the web types are regenerated with `bun run gen:api`.
- Tenant identifiers never appear in request bodies, query strings or event payloads sent to clients.
- The 016 ops routes (`openapi.eval.yaml`) and error codes are checked by `services/api/tests/contract/test_openapi_eval.py`.
- Error codes live in `specs/001-platform-foundation/contracts/error-codes.md` (plus the per-feature `specs/00N-*/contracts/error-codes.md`), `services/api/app/core/errors.py` and `messages/*.json` (`errors.*`).
