# Data Model: Voice Brief (Bahasa)

All tenant data is keyed `/tenantId` first (constitution II). Ids use prefixes with 10 to 40 alphanumerics. Tenant ids never appear in API bodies, responses or events. Schemas referenced below are frozen in [contracts/](contracts). **Audio is not part of any entity.**

## 1. `voice_brief` (Cosmos `jr/voice_briefs`, HPK `/tenantId,/id`, container `defaultTtl` 86400 s)

| Field | Type | Notes |
|---|---|---|
| `id` | string | `vb-...` |
| `tenantId`, `userId` | string | From `TenantContext` only; never returned |
| `status` | enum | see state machine (section 2) |
| `createdAt`, `updatedAt` | datetime | `expiresAt` = `createdAt` + 24 h (derived, shown to the user) |
| `clientRequestId` | uuid | Idempotency key (10 min) |
| `replaces` | string | Previous `vb-` when re-sent with another spoken language |
| `sample` | bool | Demo sample clip (demo sessions only) |
| `spokenLocale` | enum | `id-ID`, `en-US` |
| `audio` | object | `{durationMs, inputMime, transcoded: bool, bytes}` metadata only |
| `speech` | object | `{endpointLabel, region, apiVersion, latencyMs, retries, phraseListSize}` |
| `transcript` | object | `{original, current, edited: bool, confidence (0..1), phrases: [{offset, length, confidence}], maskedSpans: [{offset, length, kind: phone, email}]}`; `current` at most 1,000 chars; both masked |
| `screenings` | array | Newest last: `{at, textHash, decision: allow, block, unavailable, reasonCode, gateVersion, findings: [TranscriptFinding], packVersions: [{packId, version}], rulesFingerprint}` |
| `mapping` | object | `{at, textHash, deployment, effort, degraded: bool, latencyMs, repaired: bool, proposedBrief: partial CampaignBrief, fieldStates: [FieldState], productCandidates: [{skuClusterId, name, confidence, cutoutReady}], notUsable: [{kind, quote, reasonKey}]}` |
| `confirmations` | array | `{field, action: confirmed, edited, at}` |
| `runId` | string | Set when used by admission |
| `usage` | object | `{speechSeconds, inputTokens, outputTokens, reasoningTokens, usd}` |

`TranscriptFinding` = 008 `rule-finding.v1` with `field: transcript`, `detector: deterministic`, `target: user` and `evidence.{quote, start, end}` as offsets into `transcript.current`.

`FieldState` = `{field, status: said, inferred, from_settings, missing, not_supported, confidence, quote, highlight: bool, highlightReason: inferred, low_confidence, low_speech_confidence, ambiguous, missing_required, none, suggestion: bool}`.

Validation: `current` 1 to 1,000 chars; at most 20 screenings per draft; `proposedBrief` validates against the partial CampaignBrief rules of 006 (estimate/pre-check semantics: only goal, channels and languages required).

## 2. State machine (`voice_brief.status`)

```text
(upload) -> transcribed --screen--> screened --map--> mapping --ok--> mapped --all highlights resolved--> confirmed --admission--> used
                  |                    |                  |                  |
                  +--G1 block--> blocked (edit transcript -> re-screen allowed)
                  +--G1 error--> screen_unavailable (retry screen)
                                                    +--fail--> map_failed (retry map once, or typed form)
any non-terminal --discard / newer upload / consent withdrawn--> discarded (document deleted; newer upload marks then deletes)
TTL 24 h deletes the document in any state (a `used` draft's provenance lives on the run)
```

Rules: `transcript` edits allowed in `transcribed`, `screened`, `blocked`, `mapped` (edit returns the draft to `screened` or `blocked`, clears `mapping` and `confirmations`); `map` allowed only in `screened` with the latest screening `allow` and `textHash` equal to the current text; `confirm` allowed in `mapped`; status becomes `confirmed` when no field has `highlight: true` without a confirmation; admission accepts only `confirmed`.

## 3. `voice_consent` (Cosmos `jr/tenants`, HPK `/tenantId`, id `vcn-<sha256(userId)[:24]>`)

`{type: voice_consent, tenantId, userId, version, language: id, en, grantedAt, withdrawnAt, history: [{version, action: granted, withdrawn, at}]}`. Current means `withdrawnAt` null and `version` equals `voice.yaml` `consentVersion`.

## 4. Run document additions (`jr/runs`, type `run`, kind `campaign`)

`campaign.brief.voiceBriefId` (from the 015 CampaignBrief patch) and `campaign.voice`:

| Field | Type | Notes |
|---|---|---|
| `voiceBriefId` | string | `vb-...` |
| `transcript` | string | Accepted, masked transcript (at most 1,000 chars) |
| `edited` | bool | Seller edited the transcript |
| `spokenLocale`, `durationMs`, `sample` | | |
| `screening` | object | `{decision, reasonCode, gateVersion, ruleIds[], packVersions[]}` |
| `fields` | array | `{field, status, action: confirmed, edited, accepted, accepted_default}` (`accepted`: said and not highlighted, left as proposed) |
| `degraded` | bool | Mapping served by `chat-fallback` |

Included in the 010 audit record of the run (`campaign.run_completed` references). Retention: the run's normal retention.

## 5. Usage and audit

- `usage_ledger`: `speech_usage` `{voiceBriefId, seconds, region, usd}`; 006 `text_usage` with `role: voice_mapping` `{voiceBriefId, deployment, effort, inputTokens, outputTokens, reasoningTokens, usd}`; 0 credits, no reservation or settle.
- `audit` (additive actions, ids and codes only): `voice.consent_granted` `{consentVersion, language}`, `voice.consent_withdrawn` `{consentVersion, draftsDeleted}`, `voice.input_blocked` `{voiceBriefId, reasonCode, gateVersion, sample}`.

## 6. Configuration (`services/api/config/voice.yaml`, schema `voice-config.v1`)

| Key | Default | Notes |
|---|---|---|
| `enabled` | true | Also `VOICE_BRIEF_ENABLED` app setting (kill switch wins) |
| `maxSeconds` / `minSeconds` | 60 / 1 | Server accepts up to `maxSeconds + 1` |
| `maxBytes` | 2097152 | |
| `acceptedMime` | `audio/webm`, `audio/ogg`, `audio/mp4`, `audio/mpeg`, `audio/wav` | with codecs parameters |
| `locales` | `id-ID`, `en-US` | |
| `transcribeTimeoutS` / `mapTimeoutS` | 30 / 60 | |
| `transcriptMaxChars` | 1000 | |
| `highlightThreshold` / `phraseConfidenceThreshold` / `lowTranscriptConfidence` | 0.7 / 0.6 / 0.7 | |
| `productMatch` | `{accept: 0.8, margin: 0.15, fuzzyMin: 85, maxCandidates: 3}` | |
| `limits` | `{inFlightPerUser: 1, perMinutePerUser: 6, tenantDaily: 30, demoTenantDaily: 60, idempotencyMinutes: 10}` | |
| `phraseList` | `{max: 200, marketplaceTerms: [...], includeProducts: true, includeOccasions: true, includeChannels: true}` | |
| `amountWords` | table | `ribu`, `rebu`, `rb`, `k`, `juta`, `goceng`, `ceban`, `gocap`, `cepek`, ... |
| `consentVersion` | `voice-consent-2026.10.1` | |
| `draftTtlHours` | 24 | Must equal the container TTL (startup check) |

App settings (api): `VOICE_BRIEF_ENABLED`, `AZURE_SPEECH_ENDPOINT`, `SPEECH_API_VERSION=2025-10-15`, `SPEECH_LOCATION_LABEL=eastus2`, `AZURE_COSMOS_VOICE_CONTAINER=voice_briefs`.

## 7. Client state (browser, not persisted except spoken language)

`useVoiceBrief` states: `consent_needed`, `requesting_permission`, `denied`, `unsupported`, `disabled`, `ready`, `recording`, `sending`, `transcribing`, `review`, `screening`, `blocked`, `mapping`, `applied`, `error`. The recording `Blob` lives in memory only; spoken language in `localStorage` key `jr.voice.locale`; `touchedFields` from the 006 form state is sent with the mapping request so suggestions (FR-032) are computed server-side.
