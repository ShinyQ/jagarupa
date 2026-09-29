# Contracts: 008 Rules Packs and Compliance Engine

Frozen before implementation (constitution XIII). Implementation copies them into the repo-level `contracts/` directory checked by CI on every pull request without Azure. Changes to 006 contracts are additive within v1. All JSON Schemas are flat (no `anyOf`, `oneOf`, `allOf`).

| File | Repo location | CI check |
|---|---|---|
| [rules-pack.v1.schema.json](rules-pack.v1.schema.json) + [examples/rules-pack.reg-halal-id.example.json](examples/rules-pack.reg-halal-id.example.json), [examples/rules-pack.tenant-bank.example.json](examples/rules-pack.tenant-bank.example.json) | `contracts/rules/`; instances `services/api/rules_packs/**/*.yaml` | every pack YAML validates; unique rule ids; seller and console explanations in both languages for every rule; source ids defined; dates ordered; tighten-only for tenant, brand and category extensions; blocklist-flagged lexicons have no conditions or exceptions; generated blocklist sections in `infra/data/blocklists/*.txt` equal packs |
| [rules-evaluators.v1.schema.json](rules-evaluators.v1.schema.json) | `contracts/rules/` | every rule's `params` validates against `$defs[evaluator]` and `secondaryParams` against `$defs[secondaryEvaluator]`; every evaluator id has a registered implementation (`app/rules/evaluators/registry.py`) |
| [rule-finding.v1.schema.json](rule-finding.v1.schema.json) | `contracts/rules/` | engine outputs in the fixture suite validate; mapping to 006 `PrecheckFinding` and to guardian-verdict.v1 findings round-trips (ruleId, severity, messageKey, params, verified) |
| [resolved-rules.v1.schema.json](resolved-rules.v1.schema.json) + [examples/resolved-rules.umkm.example.json](examples/resolved-rules.umkm.example.json) | `contracts/rules/` | resolution fixtures validate; fingerprint deterministic |
| [copy-rules.v1.schema.json](copy-rules.v1.schema.json) + [examples/copy-rules.bank.example.json](examples/copy-rules.bank.example.json) | `contracts/rules/` | `copy_checks` and `text_checks` outputs validate; required disclaimers equal the LF catalog strings for the bank fixture briefs |
| [rule-confirmation.v1.schema.json](rule-confirmation.v1.schema.json) + [examples/rule-confirmation.example.json](examples/rule-confirmation.example.json) | `contracts/rules/` | stored confirmations validate; 010 reads this shape |
| [rules-llm-judgment.v1.schema.json](rules-llm-judgment.v1.schema.json) | `contracts/rules/` | strict structured-output lint (every property required, `additionalProperties: false`); pydantic model compatible |
| [campaign-brief.v1.patch.json](campaign-brief.v1.patch.json) | merged into `contracts/campaign/campaign-brief.v1.schema.json` (006) | 006 brief examples still validate; bank fixture with reward and ranking claim validates |
| [run-event.rules.patch.json](run-event.rules.patch.json) + [examples/rules.resolved.event.json](examples/rules.resolved.event.json) | merged into `contracts/events/run-event.v1.schema.json` (after 007) | all event examples 001 to 008 validate |
| [openapi.rules.yaml](openapi.rules.yaml) | surface of `contracts/openapi/api.snapshot.json` | 001 snapshot diff; `PrecheckResult` change additive |
| [error-codes.md](error-codes.md) | `services/api/app/core/errors.py` + `messages/*.json` | i18n parity for `errors.*` |
| [pack-catalog.md](pack-catalog.md) | authoring source for `services/api/rules_packs/` | catalog test: every rule id listed exists in exactly one pack with the listed severity, check type and evaluator |
| MCP tool schemas | none in 008 (011 may wrap a read-only "check claims" tool later) | n/a |

Rules (inherited from 001, 006, 007): no tenant ids in request bodies, queries, paths, events or responses (pack `binding` is never returned); paths are api paths behind the web tier; no new BFF Route Handler (Server Actions only); event payloads carry references and counts, never rule wording, user text or URLs; `reasonText` of confirmations is never placed in events, logs or telemetry.

## Hook interfaces (Python protocols in `services/api/app/campaign/hooks/`, 006 registry)

Implemented by `RulesHookImpl` (`services/api/app/rules/hook_impl.py`), registered at api startup, replacing the 006 default:

- `RulesHook.resolve(ctx, brand, brief, at: date | None) -> ResolvedRuleSet` (additive): selection, merge, snapshot; summary is `resolved-rules.v1`.
- `RulesHook.precheck(ctx, brief, brand) -> list[PrecheckFinding]` (006 signature kept; each item is a `rule-finding.v1`; deterministic only). Admission builds `PrecheckResultV8` with `packVersions` and `rulesFingerprint` from the run snapshot.
- `RulesHook.copy_checks(ctx, copy, brief, brand) -> CopyRules` (006 signature kept; returns `copy-rules.v1` with stage `copy`; deterministic then LLM-assisted).
- `RulesHook.text_checks(ctx, texts: dict[field, str], brief, brand, stage) -> CopyRules` (additive; used by the 007 text bridge for OCR text at `in_loop` and `final`; deterministic only; verifies required disclaimers at `final`).
- `RulesHook.vision_rules(ctx, brand, brief, stage) -> list[VisionRule]` and `RulesHook.generation_constraints(ctx, brand, brief) -> list[GenerationConstraint]` (additive; also present inside `CopyRules`).
- `RulesHook.channel_checks(ctx, composed, brand) -> list[RuleResult]` (additive; delegates to a `ChannelPackProvider` registered by 009; the 008 default returns `not_evaluated` with reason `pack_unresolved` for every CH id, so 007 keeps CH gates `not_evaluated`).

Provided to 007: `SlopDefinitionProvider` backed by pack `global/slop-detector` (`kind: slop_definition`, body file validated against 007 `slop-detector.v1`), with the 007 file-backed provider as fallback when the pack store is unreachable at startup.

Consumed from 004: `BrandService.resolve` (profile, category, banned terms, `rules_packs` references, regulated summary with per-product halal status and registrations, halal answer). Consumed from 001: tenant context (tier, roles, settings `sector`).

Provided to 010: `GET /api/v1/runs/{runId}/rules` (open MAJOR findings, confirmations and countersign status); approval requires no open MAJOR finding and no `pending_countersign` confirmation for enterprise tenants.
