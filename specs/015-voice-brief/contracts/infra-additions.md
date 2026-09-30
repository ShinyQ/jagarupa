# Infrastructure additions (015, additive to 002)

All changes are additive to the 002 contracts (`resource-inventory.yaml`, `app-settings.md`, `role-matrix.md`) and `docs/deployment/00-conventions.md`. Region placement follows doc 21 and synthesis day 0 (Speech id-ID in East US 2, **UNVERIFIED** until spike S12).

## Resource inventory patch

```yaml
resources:
  # optional, only when JR_DEPLOY_SPEECH_DEDICATED=true (default false)
  - {id: speech, type: Microsoft.CognitiveServices/accounts, name: "spch-jr-{env}-{token}", location: locationSpeech, kind: SpeechServices, sku: S0, customSubDomain: true, disableLocalAuth: true, optional: true, flag: JR_DEPLOY_SPEECH_DEDICATED}
cosmosContainers:
  - {name: voice_briefs, partitionKey: [/tenantId, /id], defaultTtl: 86400}
parameters:
  - {name: locationSpeech, default: eastus2, note: "used only by the optional dedicated Speech account; change only after spike S12 and update the consent location label"}
  - {name: deploySpeechDedicated, azdEnv: JR_DEPLOY_SPEECH_DEDICATED, default: false}
```

Default path (flag off): Speech runs on the existing Foundry AIServices account `ai-jr-eus2-{token}` (kind `AIServices` includes Speech; custom subdomain and `disableLocalAuth: true` already set by 002). No new resource.

## Role matrix patch

| # | Principal | Role | Scope |
|---|---|---|---|
| A2 (existing) | id-jr-api | Cognitive Services User | ai-jr-eus2-* (now also covers Speech fast transcription) |
| A13 (optional) | id-jr-api | Cognitive Services Speech User | spch-jr-* (only when the flag is on) |
| D-add (optional) | Operator and pipeline | Cognitive Services User | spch-jr-* (spike and live tests) |

The `sp-jr-gh-dev` ABAC condition (G2) gains the Cognitive Services Speech User role id so the pipeline can assign A13.

## App settings patch (`ca-jr-api`)

| Setting | Value |
|---|---|
| `VOICE_BRIEF_ENABLED` | `true` (kill switch; `false` hides voice) |
| `AZURE_SPEECH_ENDPOINT` | `AZURE_AI_ENDPOINT` by default; the dedicated account endpoint when the flag is on |
| `SPEECH_API_VERSION` | `2025-10-15` (fast transcription) |
| `SPEECH_LOCATION_LABEL` | `eastus2` by default; `locationSpeech` when the flag is on (shown in the consent text) |
| `AZURE_COSMOS_VOICE_CONTAINER` | `voice_briefs` |

azd outputs add `AZURE_SPEECH_ENDPOINT` and `SPEECH_LOCATION_LABEL` (no secrets). `ca-jr-web` gets no new setting (the web never calls Speech).

## Conventions doc rows (00-conventions)

- Resource inventory: "Speech (optional) `spch-jr-{env}-{token}` | `locationSpeech` (default eastus2) | SpeechServices S0, local auth disabled, only with `JR_DEPLOY_SPEECH_DEDICATED=true`; default path uses `ai-jr-eus2-*`".
- Cosmos containers list gains `voice_briefs` (TTL 24 h).
- Parameters table gains `locationSpeech`.

## Data location disclosure

Audio and transcripts are processed in East US 2 (or `locationSpeech`), transcripts also by `chat` in East US 2; drafts and run provenance are stored in Indonesia Central. The consent text (`voice.consent.*`) and the 001 privacy notice name these locations (constitution XI). Speech data logging stays off on the account.
