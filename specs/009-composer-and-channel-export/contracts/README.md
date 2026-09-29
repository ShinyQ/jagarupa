# Contracts: 009 Composer and Channel Export

Frozen before implementation (constitution XIII). Implementation copies them into the repo-level `contracts/` directory checked by CI on every pull request without Azure. Changes to 003, 006, 007 and 008 contracts are additive within v1. All JSON Schemas are flat (no schema combinators); nullable fields use type arrays.

| File | Repo location | CI check |
|---|---|---|
| [channel-pack-catalog.v1.schema.json](channel-pack-catalog.v1.schema.json) + [channel-pack-catalog.md](channel-pack-catalog.md) | `contracts/channels/`; instance `services/api/config/channel_packs.yaml` | YAML validates; cross-field lint (006 seed values unchanged, unique ids, `genRequest` edges multiple of 16 and 655,360 to 8,294,400 px, `generationMode` vs `aiGenerationAllowed`, overlay-free packs text 0, safe zone inside canvas, each pack in exactly one group, every group ref used by 004 `channel_packs_refs.yaml` exists, i18n keys present); rows equal the catalog table |
| [channel-check.v1.schema.json](channel-check.v1.schema.json) | `contracts/channels/` | provider outputs in the CH fixture suite validate; mapping to 008 `ruleResult` and to guardian-verdict.v1 findings round-trips |
| [validate-channel-spec.request.v1.schema.json](validate-channel-spec.request.v1.schema.json), [validate-channel-spec.response.v1.schema.json](validate-channel-spec.response.v1.schema.json) + examples | `contracts/channels/` | examples validate; service outputs in tests validate |
| [mcp/validate_channel_spec.json](mcp/validate_channel_spec.json) | `contracts/mcp/validate_channel_spec.json` (registered unchanged by 011) | `scripts/lint-mcp-schemas.mjs` (no `anyOf`, `oneOf`, `allOf`); output fields are a subset of the response schema |
| [composed-asset.v1.schema.json](composed-asset.v1.schema.json) | `contracts/composer/` | stored records in the golden suite validate |
| [examples/composed-asset-input.ig_feed_4x5.json](examples/composed-asset-input.ig_feed_4x5.json) | `contracts/guardian/examples/` | validates against 007 `composed-asset-input.v1`; every Composer golden output projection validates |
| [post-fix-ops.v1.schema.json](post-fix-ops.v1.schema.json) | `contracts/composer/`; instance `services/api/config/post_fix_ops.yaml` | instance validates; every rule id exists in the rule registry (007 SLP and GRD ids, 008 packs, CH, CMP) |
| [composer-layouts.v1.schema.json](composer-layouts.v1.schema.json) | `contracts/composer/`; instance `services/api/config/composer_layouts.yaml` | instance validates; every `layoutClass` used by a pack has a `standard` template; `bank_footer_strip` exists for enterprise classes |
| [listing-pack.v1.schema.json](listing-pack.v1.schema.json) + example | `contracts/composer/` | example and api responses in tests validate |
| [run-event.composer.patch.json](run-event.composer.patch.json) + [examples/composer.asset_ready.json](examples/composer.asset_ready.json), [examples/composer.completed.json](examples/composer.completed.json) | merged into `contracts/events/run-event.v1.schema.json` (after 008) and `contracts/events/examples/` | all event examples 001 to 009 validate |
| [campaign-brief.v1.patch.json](campaign-brief.v1.patch.json) | merged into `contracts/campaign/campaign-brief.v1.schema.json` | 006 and 008 brief examples still validate; co-brand brief example validates |
| [library-asset.v1.patch.json](library-asset.v1.patch.json) | merged into `contracts/library/library-asset.v1.schema.json` (003) | 003 examples still validate |
| [openapi.composer.yaml](openapi.composer.yaml) | surface of `contracts/openapi/api.snapshot.json` | 001 snapshot diff |
| [error-codes.md](error-codes.md) | `services/api/app/core/errors.py` + `messages/*.json` | i18n parity for `errors.*` |

Rules (inherited from 001 and 006 to 008): no tenant ids in request bodies, queries, paths, events or responses; paths are api paths behind the web tier; no new BFF Route Handler (Server Actions only); files reach the browser only through per-blob 15-minute read links; event payloads carry references, statuses and counts, never copy text, URLs or binaries.

## Hook implementations and additive changes

- `ComposerHook.compose(ctx, candidate, copy, brand, channels, post_fixes) -> ComposeResult` (006 signature) implemented by `ComposerHookImpl`, registered at api startup. `ComposeResult = {composed: list[composed-asset-input.v1], missing: [{channelId, reason}], catalogVersion}`; `candidate` may be null when every selected channel is `cutout_on_white` or `real_photo_only`.
- `RulesHook.channel_checks(ctx, composed, brand, ocr=None) -> list[RuleResult]` (008): additive optional `ocr` (Read lines with boxes from the 007 final gate); 008 delegates to `ChannelPackProviderImpl.channel_checks`. The provider also implements `resolve_group(ref) -> {groupId, version, resolved}` used by 008 resolution for `channel/*` references.
- 007 final gate: passes its OCR lines to `channel_checks` and maps `delegated` CH results with `visionInstruction` into its vision judge prompt; `guardian_gates.yaml` gains CH-001 to CH-027 entries (source `rules_hook`).
- Layout role mapping to 007 `composed-asset-input.v1`: `registration` maps to `other`, `ai_label` maps to `disclaimer`, and `partner_mark` maps to `other` so that REG-OJK-04 ("exactly one approved logo") counts only the tenant logo.
- 006 additive: run doc `composer` block; brief `enterprise.partnerId` (optional); admission check `COBRAND_PERMISSION_MISSING`.
- 003 additive: LibraryAsset `partner` object (enterprise only).
- MCP: 011 registers `validate_channel_spec` with [mcp/validate_channel_spec.json](mcp/validate_channel_spec.json) and calls `POST /api/v1/channel-packs/validate` with the tenant from its server context.
