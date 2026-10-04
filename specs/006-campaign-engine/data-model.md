# Data Model: Campaign Engine and Studio

All documents are tenant-owned and keyed `/tenantId` first (constitution II). Ids use prefixes with 10 to 40 alphanumerics. Tenant ids never appear in API bodies, events or responses. Schemas referenced below are frozen in [contracts/](contracts).

## 1. Run document additions (`jr/runs`, HPK `/tenantId,/id`, type `run`, kind `campaign`)

| Field | Type | Notes |
|---|---|---|
| `campaign.brief` | CampaignBrief v1 | As submitted (validated); `lineage.fromRunId` when restored (FR-007) |
| `campaign.claimConfirmations` | array | MAJOR claim findings confirmed by the user at start: `{ruleId, confirmedBy, at}` |
| `campaign.g1` | object | 001 input gate decision (allow/block, reasonCode, gateVersion) |
| `campaign.profile` | CampaignProfile | Snapshot: `loopCap`, `nDefault`, `nChosen`, `nReason`, `draftQuality`, `finalQuality`, `productRequired`, `maxProducts`, `languages`, `copyLimits`, `pickTimeoutS`, `activeDeadlineS`, `draftDeadlineS`, `profileVersion` |
| `campaign.structuredBrief` | StructuredBrief v1 | Output of the Brief agent |
| `campaign.brandSnapshotId` | string | Points to the `campaign_brand_snapshot` doc |
| `campaign.renderPlan` | 005 RenderPlan summary | Targets, masters, drafts, finals, refine cap |
| `campaign.pick` | object | `{state: none, awaiting, received, auto, skipped}`, `candidateId`, `requestedAt`, `expiresAt`, `by`, `auto` |
| `campaign.loopsUsed` | int | 0 to `loopCap` |
| `campaign.outcome` | enum | `passed`, `needs_review`, `partial`; `none` for failed or cancelled runs without a candidate; null while running |
| `campaign.resultId` | string | `cr-...` |
| `campaign.activeMs` | int | Active processing time used by the deadline (FR-017) |
| `campaign.degraded` | bool | Any agent served by `chat-fallback` |
| `campaign.replay` | object | For kind `campaign_replay`: `{replayId, sourceRunId}` |
| `image.*` | 005 | Requested and served engine, fallback, estimate, actual |

State: 001 run states. Campaign sub-state for the UI is derived from events (no extra state machine on the run beyond `pick.state`).

## 2. `campaign_brand_snapshot` (runs container)

`{id: bs-..., tenantId, runId, brandId, kitVersion, source, rubricId, rubricVersion, rulesPacks[] (packId, version, resolved), register, sapaan, emojiBudget, presets[] (presetId, default, lut, weight), bannedTerms[], product: {skuClusterId, halal: {status, certNumberRef}, registrations[]}, playbookCitations[] (optional, from the 008 UMKM playbook guidance: sourceId, locator, excerptHash), createdAt}`. Full brand is not duplicated; `kitVersion` pins it (004 versions are immutable).

## 3. `campaign_candidate` (runs container, id `cand-...`)

| Field | Type | Notes |
|---|---|---|
| `runId`, `index` (0..3), `loop` (0..2), `stage` | | `draft`, `refine`, `final` |
| `shotSpec` | ShotSpec v1 | Validated; `promptHash` (sha256 of the rendered prompt) |
| `references` | array | `{assetId, role: product_cutout, style, store, prop, previous_candidate, cutoutId?}` in send order |
| `path` | enum | `edit_mask`, `edit_refs`, `generate`, `none` (non-generative channels) |
| `generationId` | string | 005 `g-...` |
| `composite` | CompositeRecord | `{cutoutId, box: [x,y,w,h], scale, featherPx, coreErodePx, shadowSource: model, code, none, colorMatch: {method: reinhard_edge, ringPx, deltaECap, applied}, rawGenerationId, placementSource?: planned, detected, detectScore?, erasedPx?}`; `box` is the tight product box of the trimmed cutout and may leave the frame when the engine drew the product at an edge (research R6); null when no product |
| `workingRef` | string | Blob path of the composited candidate |
| `safety` | enum | `pass`, `needs_review`, `blocked` (from 005) |
| `verdicts` | array | GuardianVerdict v1 per stage |
| `status` | enum | `ready`, `blocked`, `discarded`, `picked`, `best`, `final` |
| `chips` | array | reason chip ids |

Transitions: `ready` > `picked` (pick) or `discarded` (not picked); `picked` > refine candidates (`stage: final`, new docs, `loop` 0..cap) > `best` (chosen result) ; `blocked` terminal.

## 4. `campaign_copy` (runs container, id `cc-...`)

`{runId, candidateId, languages: {id: CopyVariant, en?: CopyVariant}, register, checks: {bannedPhrases[], emDash, exclamations, words, emoji, factsFound[]}, rewrites (0..1), flags[], disclaimers[] ({ruleId, text, lang} from rules hook), findings[]}`; `CopyVariant = {headline, caption, cta, hashtags[], placeholders[]}`.

## 5. `campaign_result` (runs container, id `cr-...`)

Matches `campaign-result.v1`: `{runId, outcome, candidateId, pickedCandidateId, loopsUsed, loopCap, copyId, composedAssets[] (from 009 hook; empty until installed), composition: done, pending, failed, approval: pending_approval (default hook), missing[] (for partial), findingsSummary {blocker, major, minor}, costActual {credits, idr, usd}, auditId}`.

## 6. `campaign_replay` (runs container, id `rp-...`, no TTL)

`{sourceRunId, pinnedBy, pinnedAt, label, chunk (0..n), events: [{offsetMs, type, data}], result, candidateRefs[]}`; at most 5 per tenant (count check on pin). Unpin deletes all chunks and releases the `pinned` marker on referenced blobs.

## 7. `preset_preference` (`jr/brands`, HPK `/tenantId,/id`, id `pp-<brandId>`)

`{brandId, weights: {presetId: number}, floor: 0.10, chipCounts: {presetId: {chipId: n}}, updatedAt, etag}`; optimistic concurrency on update.

## 8. Usage and audit

- `usage_ledger`: `text_usage` entries per agent call `{runId, role, deployment, effort, inputTokens, outputTokens, reasoningTokens, usd}`; image entries from 005; one settle per run (001).
- `audit`: `campaign.run_completed` with the FR-058 record (references to the docs above), `campaign.pick`, `campaign.replay_pinned`, `campaign.replay_unpinned`, `safety.g3_dropped`.

## 9. Configuration (YAML, versioned)

| File | Content |
|---|---|
| `campaign_profile.yaml` | Single profile for every tenant (no tier): `nDefault: 4`, `draftQuality: low`, `finalQuality: medium`, `productRequired: true`, `maxProducts: 1`, `languages`, `copyLimits {captionWords, exclamations, hashtagsMax}`, `pickTimeoutS: 600`, `activeDeadlineS: 600`, `draftDeadlineS: 180`, `briefFields` (visible, required); `loopCap: 2` (rubric `refine.max_loops` may lower it, never raise it) |
| `brief_catalog.yaml` | Goals, occasions (with date windows), promo types, field length limits |
| `context_pack_id.yaml` | Settings, props, light, negative list (doc 20 technique 4), per category |
| `reason_chips.yaml` | Chip ids, label keys, weight effects |
| `banned_phrases_copy.yaml` | Seed EN and ID lists (doc 20 section 3) until 008 packs install |
| `channel_packs.yaml` | Seed fields per R16 |

## 10. In-memory runtime

- `PickGate` per run in the 001 registry: `future`, `expiresAt`, `candidateIds`; cleared on terminal state.
- `CampaignProgress` messages between executors: `BriefOut`, `BrandContext`, `ReferenceSet`, `ShotSpecBatch`, `Drafts`, `Picked`, `Candidate(loop, cap)`, `Verdict(candidate, loop, cap)`, `CopyOut`, `Composed`, `Final`.

## 11. Validation rules (from spec)

- Brief: FR-001 to FR-005 (lengths, enums, price and period rules, halal and registration toggles only from regulated data).
- Candidate count N in {1, 2, 4}; loop in 0..cap; cap 2 from data (schema allows 1 to 2).
- Findings: `ruleId` pattern `^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$` (for example `PROD-01`, `SLP-C09`, `HAL-01`, `BPOM-FOOD-01`).
- Copy: FR-053 limits from profile.
