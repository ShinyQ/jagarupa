# Contracts: 015 Voice Brief (Bahasa)

Frozen before implementation (constitution XIII). Implementation copies them into the repo-level `contracts/` tree checked by CI on every pull request without Azure. Everything is flat (no `anyOf`, `oneOf`, `allOf`); responses carry no tenant or user ids and never audio. **No new run event types, no new run kind and no MCP tools** are added: voice steps are synchronous api operations and only the campaign run started from the filled form is a run (006).

| File | Repo location | CI check |
|---|---|---|
| [openapi.voice.yaml](openapi.voice.yaml) | surface of `contracts/openapi/api.snapshot.json` | 001 snapshot diff (10 voice operations; `createRun` brief gains `voiceBriefId`); flat lint |
| [voice-brief.v1.schema.json](voice-brief.v1.schema.json), [examples/voice-brief.mapped.example.json](examples/voice-brief.mapped.example.json) | `contracts/voice/` | example validates; findings validate against 008 `rule-finding.v1`; `proposedBrief` validates as a partial merged CampaignBrief; no `tenantId`/`userId` property |
| [brief-mapping.v1.schema.json](brief-mapping.v1.schema.json), [examples/brief-mapping.demo.example.json](examples/brief-mapping.demo.example.json) | `contracts/voice/` | strict lint (every property required, `additionalProperties: false`); pydantic `BriefMapping.model_json_schema()` compatible; occasion enum equals the merged CampaignBrief occasion enum plus `""`; recorded response fixtures validate |
| [voice-options.v1.schema.json](voice-options.v1.schema.json), [examples/voice-options.demo.example.json](examples/voice-options.demo.example.json) | `contracts/voice/` | example validates |
| [voice-consent.v1.schema.json](voice-consent.v1.schema.json) | `contracts/voice/` | schema check |
| [voice-config.v1.schema.json](voice-config.v1.schema.json), [examples/voice-config.example.json](examples/voice-config.example.json) | `contracts/voice/` | `services/api/config/voice.yaml` validates; `draftTtlHours` equals the Cosmos container TTL in Bicep |
| [campaign-brief.v1.patch.json](campaign-brief.v1.patch.json), [examples/campaign-brief.voice.example.json](examples/campaign-brief.voice.example.json) | merged into `contracts/campaign/campaign-brief.v1.schema.json` (after 008, 010, 011, 014) | every earlier 006 to 014 brief example still validates; voice example validates |
| [audit-entry.v1.patch.json](audit-entry.v1.patch.json) | merged into the 001 audit entry schema | audit action coverage test; no free-text fields except the accepted transcript inside run provenance |
| [error-codes.md](error-codes.md) | `services/api/app/core/errors.py` + `messages/*.json` | i18n parity for `errors.*` |
| [infra-additions.md](infra-additions.md) | 002 `resource-inventory.yaml`, `app-settings.md`, `role-matrix.md`, Bicep | 002 conventions check (names, tags, `disableLocalAuth`, no `listKeys(`) |

Internal service functions (stable signatures, `services/api/app/voice/` unless noted):

- `VoiceBriefService.create(ctx, audio: bytes, mime, locale, client_request_id, sample, replaces) -> VoiceBrief`, `.get(ctx, id)`, `.current(ctx)`, `.accept_transcript(ctx, id, text)`, `.map(ctx, id, touched_fields)`, `.confirm(ctx, id, items)`, `.discard(ctx, id)`
- `SpeechClient.transcribe(audio: bytes, mime, locale, phrases) -> SpeechResult` (MI token, one retry, 30 s)
- `TranscriptScreening.screen(ctx, text, brand, product_category) -> Screening` (G1 + `RulesHook.scan_text` in parallel, reclassification R6)
- `BriefMapper.map(ctx, text, inputs) -> BriefMapping` (006 agent factory, strict output, repair, fallback) and `normalize(mapping, inputs, transcript) -> (proposed_brief, field_states)`
- `VoiceConsentService.accept(ctx, version, language)`, `.withdraw(ctx)`, `.current(ctx)`
- Additive hooks: `RulesHook.scan_text(ctx, text: str, brand, product_category: str | None) -> ScanResult(findings, pack_versions, fingerprint)` (006 protocol, default implementation: `jr-brand-banned` seed terms; 008 implementation: claims lexicons); `InputGateDecision.blocklist_hits: list[BlocklistHit]` (internal only); `CampaignAdmission` voice check and `campaign.voice` provenance writer.
