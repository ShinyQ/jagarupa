# Contracts: 007 Brand Guardian and Slop Detector

Frozen before implementation (constitution XIII). Implementation copies them into the repo-level `contracts/` directory checked by CI on every pull request without Azure. The Guardian implements the 006 hook contract `guardian-verdict.v1`; everything here is additive within v1 (new optional fields, one new route value, new schemas owned by 007). All JSON Schemas are flat (no `anyOf`, `oneOf`, `allOf`).

| File | Repo location | CI check |
|---|---|---|
| [guardian-verdict.v1.patch.json](guardian-verdict.v1.patch.json) + [examples/guardian-verdict.in-loop.json](examples/guardian-verdict.in-loop.json), [examples/guardian-verdict.final.json](examples/guardian-verdict.final.json) | merged into `contracts/campaign/guardian-verdict.v1.schema.json`; examples in `contracts/campaign/examples/` | 006 example and both 007 examples validate against the merged schema; every Guardian verdict in tests validates |
| [run-event.guardian.patch.json](run-event.guardian.patch.json) + [examples/guardian.finding.slop.json](examples/guardian.finding.slop.json), [examples/guardian.verdict.final.json](examples/guardian.verdict.final.json) | merged into `contracts/events/run-event.v1.schema.json` (after 006) and `contracts/events/examples/` | all event examples (001 to 007) validate; wrong payloads rejected |
| [vision-judgment.v1.schema.json](vision-judgment.v1.schema.json) + example | `contracts/guardian/` | strict structured-output lint (every property required, `additionalProperties: false`); pydantic `VisionJudgment.model_json_schema()` compatible |
| [composed-asset-input.v1.schema.json](composed-asset-input.v1.schema.json) + example | `contracts/guardian/` | example validates; 009 Composer output must validate (checked again in 009) |
| [guardian-report.v1.schema.json](guardian-report.v1.schema.json) | `contracts/guardian/` | report projection of a fixture run validates |
| [guardian-calibration.v1.schema.json](guardian-calibration.v1.schema.json) + example | `contracts/guardian/`; instance `services/api/config/guardian_calibration.yaml` | YAML instance validates; every threshold key referenced by a check exists |
| [slop-detector.v1.schema.json](slop-detector.v1.schema.json) | `contracts/guardian/`; instance `services/api/config/slop_detector.yaml` | instance validates; weights sum to 100; every gate check exists; every rule id has messages |
| [guardian-gates.v1.schema.json](guardian-gates.v1.schema.json) | `contracts/guardian/`; instance `services/api/config/guardian_gates.yaml` | instance validates; every gate in the UMKM template (004) and the enterprise fixture rubric has an entry |
| [openapi.guardian.yaml](openapi.guardian.yaml) | surface of `contracts/openapi/api.snapshot.json` | 001 snapshot diff |
| [error-codes.md](error-codes.md) | `services/api/app/core/errors.py` + `messages/*.json` | i18n parity for `errors.*` |
| MCP tool schemas | none in 007 (011 may expose read-only Guardian summaries later) | n/a |

Rules (inherited from 001 and 006): no tenant ids in request bodies, queries, paths, events or responses; paths are api paths behind the web tier; no new BFF Route Handler (Server Actions only); event payloads carry references and i18n keys, never prompts, fix hints, user free text, URLs or binaries.

Hook implementations (registered at api startup through the 006 registry):

- `GuardianGate.evaluate(ctx, candidate, structured_brief, brand, stage="in_loop", loop) -> GuardianVerdict` implemented by `GuardianGateImpl` (engine stage `in_loop`).
- `FinalGate.evaluate(ctx, composed, brand) -> GuardianVerdict` implemented by `FinalGateImpl`: `composed` is a list of `composed-asset-input.v1`; returns the worst asset verdict with per-asset verdicts stored; returns `not_evaluated` when the list is empty (006 default preserved).
- Consumed from 006: `RulesHook.copy_checks(ctx, copy, brief, brand) -> CopyRules` (required disclaimers with rule ids, banned phrase findings) and, for channel gates, `RulesHook.channel_checks` when 008 provides it (absent means CH gates report `not_evaluated`).
- Provided for 008: `SlopDefinitionProvider.get(ctx) -> SlopDefinition` (file-backed default; 008 registers a pack-backed provider for `global/slop-detector`).

Workflow addition (006, additive): conditional edge `final_gate -> composer` when the final verdict route is `composer_recompose` and the run's `recomposeCount` is 0, then `composer -> final_gate`; all other final routes go to `save`.
