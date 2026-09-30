# Contracts: 006 Campaign Engine and Studio

Frozen before implementation (constitution XIII). Implementation copies them into the repo-level `contracts/` directory checked by CI on every pull request without Azure. `guardian-verdict.v1` is the contract 007 implements; `campaign-result.v1` and the event types are consumed by 009, 010, 011 and dashboards. Changes are additive within v1.

| File | Repo location | CI check |
|---|---|---|
| [run-event.campaign.patch.json](run-event.campaign.patch.json) + [examples/](examples) event files | merged into `contracts/events/run-event.v1.schema.json` and `contracts/events/examples/` | 001 event schema test; stub-executor run emits only valid events |
| [campaign-brief.v1.schema.json](campaign-brief.v1.schema.json) + `examples/campaign-brief.*.json` | `contracts/campaign/` | examples validate; admission model round-trip |
| [structured-brief.v1.schema.json](structured-brief.v1.schema.json) | `contracts/campaign/` | pydantic `StructuredBrief.model_json_schema()` compatible; response_format fixture validates |
| [shot-spec.v1.schema.json](shot-spec.v1.schema.json) + `examples/shot-spec.example.json` | `contracts/campaign/` | example validates; validator table test |
| [guardian-verdict.v1.schema.json](guardian-verdict.v1.schema.json) + `examples/guardian-verdict.example.json` | `contracts/campaign/` | default hook output and example validate |
| [campaign-result.v1.schema.json](campaign-result.v1.schema.json) | `contracts/campaign/` | terminal `data.result` of campaign kinds validates |
| [campaign-replay.v1.schema.json](campaign-replay.v1.schema.json) | `contracts/campaign/` | pin round-trip validates |
| [openapi.campaign.yaml](openapi.campaign.yaml) | surface of `contracts/openapi/api.snapshot.json` | 001 snapshot diff |
| [error-codes.md](error-codes.md) | `services/api/app/core/errors.py` + `messages/*.json` | i18n parity for `errors.*` |
| MCP tool schemas | none in 006 (011 wraps library and save) | n/a |

Rules (inherited from 001): no tenant ids in request bodies, queries, paths, events or responses; paths are api paths behind the web tier; no new BFF Route Handler (Server Actions only; campaign progress through the existing runs SSE route); event payloads carry references (blob paths, ids, i18n keys), never prompts, user free text, URLs or binary. All JSON Schemas are flat (no `anyOf`, `oneOf`, `allOf`).

Hook interfaces (stable signatures, Python protocols in `services/api/app/campaign/hooks/`):

- `BrandKnowledgeHook.resolve(ctx, sku_cluster_id: str | None) -> BrandContext` (default: 004 `BrandService.resolve` + `product_regulated` for the UMKM kit from Cosmos; when 008 registers UMKM playbook guidance from `kb-umkm-playbook`, it adds optional `playbookCitations`).
- `RulesHook.precheck(ctx, brief, brand) -> list[PrecheckFinding]`, `RulesHook.copy_checks(ctx, copy, brief, brand) -> CopyRules` (required disclaimers as exact strings, banned phrase lists, findings) (default: `jr-brand-banned` + seed lists; 008).
- `GuardianGate.evaluate(ctx, candidate, structured_brief, brand, stage, loop) -> GuardianVerdict` (default: `not_evaluated`; 007).
- `ComposerHook.compose(ctx, candidate, copy, brand, channels, post_fixes) -> ComposeResult` (default: pending; 009).
- `FinalGate.evaluate(ctx, composed, brand) -> GuardianVerdict` (default: `not_evaluated` when nothing composed; 007).
- `SaveApprovalHook.save(ctx, result, audit) -> SaveResult` (default: result record with `pending_approval`; 010).

Registration: `hooks.register(name, impl)` at api startup; the workflow never imports a later feature directly.
