# Research: Voice Brief (Bahasa)

Phase 0 decisions for [plan.md](plan.md). Format: Decision, Rationale, Alternatives considered. Items marked **UNVERIFIED** are checked in the day-0 spike S12 (below) before feature code.

## R1. Speech recognition service and mode

- **Decision**: Azure AI Speech **fast transcription** (synchronous REST `POST {endpoint}/speechtotext/transcriptions:transcribe?api-version=2025-10-15`, multipart `audio` + `definition`; the api version is configuration `SPEECH_API_VERSION` and is confirmed as the latest GA version in spike S12), `locales: ["id-ID"]` or `["en-US"]`, `profanityFilterMode: "Masked"`, `channels` unset (mono). One call per recording, timeout 30 s, one retry on 429, 5xx or timeout with jitter.
- **Rationale**: Returns the full transcript in seconds for short audio (faster than real time), no storage account or polling, and the Microsoft Learn language table (checked 2026-09-30) lists `id-ID` with fast transcription support. Accepted formats include WAV, MP3, OPUS/OGG, FLAC, AAC, AMR, WebM and SPEEX; audio up to hours and hundreds of MB, far above our 60 s.
- **Alternatives considered**: Batch transcription (asynchronous, needs a Blob SAS input and polling, minutes of latency: fails SC-001); real-time Speech SDK streaming (would need a browser to Speech WebSocket, which breaks the BFF rule, or a WebSocket relay through web and api, which Container Apps HTTP proxies and the BFF helpers do not support well); Azure OpenAI audio transcription models (not in the locked GPT-6 model list and need new deployments); browser Web Speech API (sends audio to the browser vendor, inconsistent on Android and iOS, no tenancy control).

## R2. Where Speech runs (region and resource)

- **Decision**: Default to the existing Foundry AIServices account `ai-jr-eus2-{token}` (kind `AIServices`, East US 2, custom subdomain, local auth disabled), which includes Speech. Endpoint `AZURE_SPEECH_ENDPOINT` = the account endpoint; auth with a Microsoft Entra token for scope `https://cognitiveservices.azure.com/.default` from `id-jr-api` (existing role A2 Cognitive Services User covers Speech data actions). Additive fallback: optional `spch-jr-{env}-{token}` (kind `SpeechServices`, S0, custom subdomain, `disableLocalAuth: true`) behind azd flag `JR_DEPLOY_SPEECH_DEDICATED=false` and parameter `locationSpeech` (default `eastus2`), with role A13 `Cognitive Services Speech User` for `id-jr-api`. The consent text names the region from `SPEECH_LOCATION_LABEL`.
- **Rationale**: Synthesis day 0 and doc 21 put Speech id-ID in East US 2 and mark it **UNVERIFIED**; reusing the Foundry account adds no resource, no identity and no role. A flagged dedicated resource keeps a documented escape if fast transcription or phrase lists are unavailable on the shared account, without redesign.
- **Alternatives considered**: Always a dedicated Speech resource (extra resource and role for no proven need); Indonesia Central Speech (Speech availability in `indonesiacentral` not confirmed and Foundry is not offered there, doc 22); Southeast Asia by default (adds a fifth region to disclose; only chosen through `locationSpeech` if the spike requires it).

## R3. Browser capture format and constraints

- **Decision**: `MediaRecorder` with the first supported of `audio/webm;codecs=opus`, `audio/ogg;codecs=opus`, `audio/mp4` (Safari, AAC); `audioBitsPerSecond: 32000`; `getUserMedia({audio: {channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true}})`; chunks every 1 s kept in memory; stop on release, 60 s cap, `visibilitychange` hidden or track `ended` stops capture. Level meter via `AudioContext` `AnalyserNode`. Unsupported when `MediaRecorder` or `getUserMedia` is missing or no mime type is supported (some in-app browsers).
- **Rationale**: Opus at 32 kbps gives about 240 KB per minute, good for 4G (doc 07); browser noise suppression helps market noise; Safari only emits MP4/AAC.
- **Alternatives considered**: WAV via `AudioWorklet` (about 1 MB per 30 s at 16 kHz, too heavy on 4G); client-side Opus encoder library (adds bundle weight and CPU on low-end phones).

## R4. Server-side audio handling

- **Decision**: The api reads the streamed body into memory with a hard 2 MB cap, decodes it with PyAV to get the true duration (reject under 1 s or over 61 s) and a simple RMS silence check, passes WebM/Ogg Opus through unchanged, and transcodes MP4/AAC to Ogg Opus 16 kHz mono in memory before sending. Buffers are released in a `finally` block; request logging and OTel instrumentation for the voice route exclude bodies.
- **Rationale**: Client duration and mime claims are untrusted; fast transcription support of MP4 containers is not confirmed (AAC is listed), so a lossless-enough transcode avoids a format failure on iOS. In-memory only satisfies FR-011.
- **Alternatives considered**: Writing to a temp file for FFmpeg CLI (disk persistence, even if short, breaks the "never written" rule); storing in Blob with lifecycle deletion (durable copy, extra role).

## R5. Phrase list

- **Decision**: Build a per-request phrase list (cap 200 phrases, each at most 50 characters): tenant product names and aliases (003), brand name (004), occasion labels from the brief catalog including 014 additions ("12.12", "Harbolnas", "gajian", "Lebaran"), channel names ("Shopee", "Tokopedia", "TikTok Shop", "WA Status") and marketplace slang from `voice.yaml` ("flash sale", "free ongkir", "COD", "cashback", "bundling", "pre-order"). Sent as `phraseList.phrases` in the fast transcription definition when S12 confirms support for `id-ID`; otherwise omitted and the mapping relies on fuzzy product matching (R8). **UNVERIFIED**.
- **Rationale**: Product and marketplace names are exactly the words generic recognition gets wrong and the ones mapping depends on (SC-005, SC-006).
- **Alternatives considered**: Custom speech model (training data, hosting cost, out of scope); post-hoc spelling fix by the model only (loses evidence quotes).

## R6. Screening order and blocklist reclassification

- **Decision**: After transcription, run in parallel: (a) 006 `InputGate.screen` on the masked transcript (Prompt Shields user prompt, text moderation, `jr-id-terms`, `jr-brand-banned`, real-person name check), and (b) `RulesHook.scan_text(ctx, text, brand, product_category)` over the 008 claims lexicons (deterministic, offsets, rule ids, fix hints, pack versions; category from the best product candidate by fuzzy match, else the brand's business category). Combine: if G1 blocks only because of blocklist items whose terms are also matched by (b), the result is `allow` with those findings; any prompt attack, harm category at or above the G1 threshold, other blocklist item or real-person hit is `block`. Screening runs again on every accepted edit. G1 errors or timeouts give `G1_UNAVAILABLE` (fail closed). The G1 decision gains an internal additive field `blocklist_hits: [{blocklist, itemId, term}]` (not exposed in any API or event).
- **Rationale**: 008 generates part of `jr-id-terms` from the pack lexicons, so the forbidden claim would otherwise surface as an opaque refusal; the demo needs the cited finding and fix (clarification 3). Parallel execution keeps screening under 1 s.
- **Alternatives considered**: Claims scan only after mapping (flag appears 15 s later, not "live"); skip G1 for voice (constitution XI requires G1 before model calls).

## R7. Mapping schema and model call

- **Decision**: One Brief agent call through the 006 agent factory (`chat`, `reasoning_effort: xhigh`, `response_format` strict JSON Schema `brief-mapping.v1`, `verbosity: low`), fallback `chat-fallback` (Sol, `high`), one repair retry with the validation error, 60 s server deadline. Prompt: system instructions (Bahasa santai understanding, never invent, quote verbatim, claims verbatim, only listed product ids, only catalog enums, sentinels for "not said"), then delimited data blocks: `<transcript>` (untrusted user text), `<products>`, `<catalog>`, `<defaults>`, `<today>`. Strict mode requires every property to be required, so "not said" uses sentinels (`""`, `-1`, `status: "missing"`) instead of nullable types or `anyOf`.
- **Rationale**: Luna `xhigh` is the locked Brief agent (doc 22); strict structured output avoids free text; sentinels keep the schema flat (R11 in doc 18).
- **Alternatives considered**: Let the model output a CampaignBrief directly (no per-field status, confidence or quote, so no honest highlights); two calls (extract then match products) doubles latency.

## R8. Code validation and highlight rules

- **Decision**: `normalize.py` checks each non-default field: quote must be found in the accepted transcript (case-insensitive, whitespace and punctuation normalized, fuzzy ratio at least 0.9) else `missing`; product id must be in the provided list; top candidate accepted only with confidence at least 0.8 and a margin of 0.15 over the second (also cross-checked with a code fuzzy match on names and aliases, RapidFuzz token set ratio at least 85); amounts parsed from the quote with an Indonesian number-word and slang table (`ribu`, `rebu`, `rb`, `k`, `juta`, `goceng` 5,000, `ceban` 10,000, `gocap` 50,000, `cepek` 100,000, `sejuta`), and "dua lima" style pairs flagged ambiguous; dates resolved in Asia/Jakarta (next occurrence of a spoken day of month, "akhir bulan", "minggu depan") and always `inferred`. Highlight when status `inferred`, required `missing`, confidence below `highlightThreshold` (0.7), quote overlaps a phrase with speech confidence below `phraseConfidenceThreshold` (0.6), or ambiguous product or amount.
- **Rationale**: Model confidence alone is poorly calibrated; code evidence checks make SC-003 and SC-005 enforceable and stop invented values.
- **Alternatives considered**: Trust model confidence only; highlight everything (defeats the time saving of SC-007).

## R9. Draft persistence, TTL and resume

- **Decision**: Cosmos container `voice_briefs` (HPK `/tenantId,/id`, `defaultTtl: 86400`), one document per voice brief; `GET /api/v1/voice-briefs/current` returns the user's newest non-terminal draft for the resume banner. Discard deletes the document; consent withdrawal deletes all the user's drafts. Daily cap counts documents of the tenant created since 00:00 Asia/Jakarta with a completed transcription (drafts live 24 h, so the count is exact for the current day).
- **Rationale**: Native TTL gives the 24 h guarantee without a job; the container is small.
- **Alternatives considered**: `runs` container (no TTL); browser-only draft (loses screening and mapping on reload and cannot back admission checks).

## R10. Admission link and provenance

- **Decision**: Additive CampaignBrief field `voiceBriefId`. 006 admission, after permission and before G1: load the draft for the caller tenant and user; refuse `NOT_FOUND` if absent or expired, `VOICE_BRIEF_USED` if already linked to a run, `VOICE_BRIEF_UNCONFIRMED` if highlights remain. After `202`, write `campaign.voice` provenance on the run (accepted transcript, edited flag, spoken language, duration, sample flag, screening summary, field actions, degraded) and set the draft `used` with `runId`. The 010 audit record includes `campaign.voice`.
- **Rationale**: Server-side enforcement of confirmations (clarification 6) and a durable audit trail beyond the 24 h draft (constitution X).
- **Alternatives considered**: UI-only gating (bypassable); storing provenance only on the draft (expires).

## R11. Limits and idempotency

- **Decision**: In-process limiter (single api replica, 00-conventions): 1 in-flight voice operation per user (a new upload marks the user's older non-terminal draft `discarded`), 6 uploads per minute per user (token bucket), daily caps from `voice.yaml` (`tenantDaily: 30`, `demoTenantDaily: 60`). Idempotency: `clientRequestId` (UUID from the browser) cached 10 minutes in memory and stored on the draft; a repeat returns the stored draft.
- **Rationale**: Matches the 001 and 014 single-replica precedent; cheap.
- **Alternatives considered**: Cosmos-based counters (extra RU and latency on every call).

## R12. Consent text and storage

- **Decision**: `voice.consent` text in `messages/{id,en}.json` with version `voice-consent-2026.10.1` from `voice.yaml`; stored as `voice_consent` doc in `tenants` (id `vcn-<sha256(userId)[:24]>`); accept and withdraw audited. Region placeholders filled from `SPEECH_LOCATION_LABEL`. The 001 privacy notice gains a voice section.
- **Rationale**: Versioned consent satisfies UU PDP disclosure (constitution XI) and re-consent on change.
- **Alternatives considered**: Folding into the 001 first sign-in notice (voice is optional and needs its own opt-in).

## R13. Demo sample clip

- **Decision**: `public/demo/voice-sample-id.webm` (Opus, about 9 s, the demo sentence, recorded by a team member with written consent). The client fetches it and uploads it with `sample=true`; the api accepts `sample=true` only for demo sessions (`VOICE_SAMPLE_FORBIDDEN` otherwise) and marks the draft and audit as sample. The e2e uses it with Chromium's fake media device (`--use-file-for-fake-audio-capture`) to cover the recorder path.
- **Rationale**: Hall laptops often have no usable mic; the same pipeline proves the real flow (no canned transcript).
- **Alternatives considered**: Canned transcript for demo (would not prove Speech works); skipping voice in the demo (loses demo moment 2).

## R14. Latency budget

- **Decision**: Budget p90: upload 1.5 s, decode and transcode 0.3 s, Speech 3.5 s, screening 1 s (G1 and claims scan in parallel, inside the same response), UI render 0.2 s: transcript at about 6.5 s (SC-001 8 s). Mapping 18 s server time with the client starting mapping speculatively as soon as screening allows and the seller has not edited; if she edits, the speculative result is discarded and mapping reruns. Total release to filled form about 26 s p90 (SC-002 30 s).
- **Rationale**: Luna `xhigh` latency (R26) dominates; speculative start hides most of the review time.
- **Alternatives considered**: Lower effort for mapping (forbidden: Luna always `xhigh`); streaming partial fields (strict structured output returns one object; partial parsing adds complexity for little gain).

## S12. Day-0 spike: Speech id-ID (must-run before feature code, about 45 min)

1. On `ai-jr-eus2-*` with `id-jr-api` token: fast transcription of 5 golden clips (WebM Opus from Chrome, MP4 AAC from Safari, 30 s noisy) with `id-ID`: record latency, confidence, phrase list acceptance, MP4 acceptance.
2. If fast transcription or `id-ID` is refused on the shared account: deploy with `JR_DEPLOY_SPEECH_DEDICATED=true`, `locationSpeech=eastus2`, repeat; if still refused, try `southeastasia` and update the consent location label and 00-conventions.
3. Measure one Luna `xhigh` mapping call on the demo transcript (latency, reasoning tokens) to confirm R14.
Result recorded in `docs/research/99-synthesis.md` spike table and `docs/deployment/00-conventions.md` (Speech row).
