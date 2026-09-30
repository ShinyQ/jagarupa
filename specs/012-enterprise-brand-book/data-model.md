# Data Model: Enterprise Brand Book, Foundry IQ and Rubric Editor

Extends the 001, 004, 006 and 008 data models. Cosmos database `jr`; containers from 002 with hierarchical partition key `/tenantId`, `/id` unless noted. Timestamps ISO 8601 UTC, ids ULID-based. `tenantId` is storage-only and never appears in api responses. Frozen shapes are in [contracts/](contracts/). Decisions: [research.md](research.md).

## 1. Knowledge Registry (`tenants`, `type: "knowledge_registry"`, `id: "kr-<tenantId>"`)

Written by the operator provisioning step (merge semantics); api writes only `probes`, `probeMinimum`, `lastProbe`, `cacheEpoch`, `lastReindexAt`, `activeOperationRunId`. Shape: [knowledge-registry.v1](contracts/knowledge-registry.v1.schema.json).

| Field | Type | Rules |
|---|---|---|
| `state` | enum `not_provisioned`, `provisioning`, `ready`, `failed` | only `ready` enables uploads, activation, retrieval and Ask |
| `slug` | string `^[a-z0-9]{3,12}$` | empty suffix for Nusantara Prima |
| `container` | string | `ent-<tenantId>` |
| `activeFolder` | const `brandbooks/active/` | knowledge source folder |
| `knowledgeSource`, `knowledgeBase` | string | `ks-brandbooks`, `kb-brand` or suffixed |
| `kbMcpConnection` | string | `jr-kb-brand-mcp` or suffixed |
| `campaignMcpConnection` | string | `jr-mcp` (011) or tenant-specific |
| `agentName` | string | `jr-brand-agent` or suffixed |
| `agentModel` | enum `chat`, `kb-model` | R10 fallback outcome |
| `apiMode` | enum `preview`, `ga_minimal` | R3 and R4 |
| `probes` | array (0..10) | `{probeId, questionId (<= 300), questionEn (<= 300) or null, expectedRuleId}` |
| `probeMinimum` | int | 1..len(probes); default 5 for the 6 seeded probes |
| `lastProbe` | object or null | `{runId, at, passed, total, results [{probeId, passed, rank or null, latencyMs}]}` |
| `cacheEpoch` | int | bumped on activation, re-index, publish, rollback |
| `lastReindexAt` | datetime or null | 10-minute rate limit |
| `activeOperationRunId` | string or null | one activation or re-index at a time (etag guarded) |
| `provisionedAt`, `provisionError`, `_etag` | | |

## 2. Brand Book Version (`brands`, `type: "brand_book_version"`, `id: "bbv-<brandId>-<n>"`)

Shape: [brand-book-version.v1](contracts/brand-book-version.v1.schema.json). Belongs to a parent brand (sub-brands share the parent's brand book).

| Field | Type | Rules |
|---|---|---|
| `brandId`, `version` | string, int >= 1 | monotonic per brand |
| `status` | enum | see state machine |
| `files` | array (2..14) | `{fileKey, kind pdf|rules|logo, name, sizeBytes, sha256, lockup L1|L2|L3|null, colorVersion full|reversed|mono_black|mono_white|null, stagedBlob, activeBlob|null, archiveBlob|null}`; exactly one `pdf`, exactly one `rules` |
| `validation` | object | `{pages, textCoveragePct, encrypted false, ruleIds [], packRuleRefs [], warnings [{code, params}], errors [{code, params}], screening {documents, attacksDetected}}` |
| `uploadedBy`, `uploadedAt` | | Admin member id |
| `validateRunId`, `activateRunId` | string or null | |
| `indexing` | object or null | `{startedAt, endedAt, itemsProcessed, itemsFailed, purgedDocs}` |
| `probe` | object or null | copy of the registry `lastProbe` at activation |
| `activatedBy`, `activatedAt`, `supersededAt` | | |
| `_etag` | | |

State machine: `uploaded -> validating -> (ready_to_activate | rejected)`; `ready_to_activate -> activating -> (active | failed)`; `failed -> activating` (retry); `active -> superseded` when another version becomes active. `rejected`, `superseded` are terminal. At most one `active` per brand.

## 3. Enterprise Brand (`brands`, 004 `type: "brand"`)

004 fields plus: `kind` enum `brand`, `sub_brand` (default `brand`); `parentBrandId` (sub-brands only); `slug` (`^[a-z0-9-]{2,30}$`, used in file names); `activeBrandBookVersion` int or null; `activeOverlayVersion` (sub-brands); `status` adds `inactive` (sub-brand deactivation). An enterprise tenant has 1..n `brand` kind docs (hackathon: 1) and 0..10 sub-brands per brand.

## 4. Enterprise Brand Version (`brands`, `type: "brand_kit_version"`, `source: "brand_book_pdf"`)

Shape: [enterprise-brand-version.v1](contracts/enterprise-brand-version.v1.schema.json). Immutable.

| Field | Type | Rules |
|---|---|---|
| `schemaVersion`, `brandId`, `version`, `tier` (`enterprise`), `source` | | as 004 |
| `profile` | EnterpriseProfile | [enterprise-profile.v1](contracts/enterprise-profile.v1.schema.json) |
| `rubric` | Rubric | `rubric.v1` with gate `source` and banned group `source` set on every entry |
| `rulesPacks` | RulesPackRef[] | as 004; mandatory refs flagged `locked: true` (additive) |
| `brandBookVersion` | int | the brand book version the rubric and profile were curated against |
| `origin` | object | `{kind seed|edited|rollback, sourceDraftId, basedOnVersion, rollbackOf}` |
| `approval` | object or null | `{required bool, approvedBy, approvedAt}`; required iff loosening |
| `diffSummary` | array | `{section, path, before, after, loosening bool}` (<= 200 entries) |
| `confirmedBy`, `confirmedAt` | | publisher |

### EnterpriseProfile (summary)

`names {legal, short, internal}`, `taglines {id, en}`, `palette {colors [{key, role primary|secondary|accent|neutral, hex, nameId, nameEn, useId, useEn, maxAreaPct|null}], approvedPairs [{text, background, ratio, legalText bool}], forbidden [{name, hex|null, from|null, to|null, deltaE|null, maxAreaPct}], brandShareMinPct}`, `typography {headline, subheadline, body, numbers, legal, fallback}` (family plus weights), `logo {clearSpaceUnit "cap_height_N", clearSpaceX 1, minSizes {l1WidthPx, l2WidthPx, l3HeightPx, l1WidthMm, l3HeightMm}, placement {corners [top_left, bottom_left], safeMarginPct 5, socialWidthPct [22, 30], busyBackgroundPlate}, files [{lockup, colorVersion, blob}], misuse [{id, en}]}`, `tone {principles [{id, en}], defaultSapaan Anda|kamu, register formal_bank, productSapaan [{productLineId, sapaan}]}`, `language {mandatory "id", supplementary ["en"], enOnlyAllowed false}`, `layout {grid 12, outerMarginPct 5, gutterPct 1.5, footerStripPct [10, 14], footerColorKey, logoZone, aiLabel "LF-08"}`, `channelMinLegalPx {<channelId>: px}`, `productLines [{productLineId, nameId, nameEn, type savings|deposit|mortgage|credit_card|app|qris_merchant|other, audience, factsRef}]`, `cobrand` (section 7), `do [{id, en}]`, `dont [{id, en}]`, `ruleIndex [{ruleId, topic, titleId, titleEn}]` (from `brand-rules.md`).

## 5. Brand Draft (`brands`, 004 `type: "brand_kit_draft"`, enterprise)

Shape: [enterprise-brand-draft.v1](contracts/enterprise-brand-draft.v1.schema.json). One per brand or sub-brand.

| Field | Type | Rules |
|---|---|---|
| `brandId`, `basedOnVersion` | | active version at creation |
| `target` | enum `brand`, `sub_brand_overlay` | |
| `profile`, `rubric`, `rulesPacks` | | for `brand` drafts |
| `overlay` | SubBrandOverlay | for `sub_brand_overlay` drafts |
| `editState` | enum `editing`, `awaiting_approval` | |
| `classification` | enum `neutral`, `tightening`, `loosening` | recomputed on every save |
| `looseningItems` | array | `{section, path, before, after}` |
| `validation` | object | `{errors [{code, path, params}], warnings [...]}` |
| `createdBy`, `submittedBy`, `submittedAt` | | |
| `rejection` | object or null | `{by, at, reason (<= 500)}` last rejection |
| `_etag` | | `If-Match` on every write |

Transitions: create (`editing`) -> save* -> submit: if `classification != loosening` publish immediately (new version, draft deleted); else `awaiting_approval` -> approve by Compliance member != `submittedBy` (publish) or reject (`editing` with `rejection`). Discard deletes the draft (Admin only). Any save while `awaiting_approval` returns it to `editing`.

## 6. Sub-brand Overlay Version (`brands`, `type: "sub_brand_overlay_version"`, `id: "sbo-<brandId>-<n>"`)

Shape: [sub-brand-overlay.v1](contracts/sub-brand-overlay.v1.schema.json). Immutable.

`overlay {profile {name, taglines, logoFiles [], accentColorKey (must exist in parent palette), sapaan, register, photographyNotes [{id, en}], productLines [], extraDo [], extraDont [], cobrand (tighten only)}, rubric {addGates [], addBannedTerms {group: {id [], en []}}, passThreshold|null (>= parent), weightShifts [{criterionId, delta}] (only increases legal_and_claims), addPacks []}}`, `parentVersionAtPublish`, `origin`, `approval`, `diffSummary`, `confirmedBy`, `confirmedAt`.

Resolution: `resolve(sub) = merge(parent active version, overlay)`; merged `rubric.id` = `<parent rubric id>+<sub slug>`; resolved `warnings` include `subbrand.overlay_invalid` if re-validation fails (then admission refuses with `SUBBRAND_OVERLAY_INVALID`).

## 7. Co-brand Rules (`profile.cobrand`)

`{enabled bool, partnerMarkMaxScalePct 40..80 (default 60), placement after_label|opposite_corner, joiningLabelKey "cobrand.label.bersama"|"cobrand.label.dengan"|"cobrand.label.x", partnerPaletteMaxSharePct 0..25 (default 15), partnerClaimsInHeadline not_allowed|allowed (default not_allowed), permissionRequired const true, ruleIds ["BRD-COB-01", "BRD-COB-02", "BRD-COB-03"]}`.

## 8. BrandContext (`runs`, `type: "brand_context"`, `id: "bctx-<runId>"`) and cache (`brands`, `type: "brand_context_cache"`, `id: "bcc-<sha16>"`)

Shape: [brand-context.v1](contracts/brand-context.v1.schema.json) (the 006 BrandContext plus the fields below; 006 `citations` are these citations).

| Field | Type | Rules |
|---|---|---|
| `status` | enum `ok`, `reused`, `degraded` | |
| `mode` | enum `enterprise_kb`, `umkm_playbook`, `none` | |
| `fallback` | enum `none`, `ga_minimal` | |
| `brandBookVersion` | int or null | pinned |
| `passages` | array (<= 12 at Brand Knowledge, <= 30 total with refine lookups) | `{passageId, topic, text (<= 1200 chars), citation}` |
| `citation` | object | `{refId, sourceFile, page|null, section|null, ruleIds [], excerpt (<= 300)}` |
| `lookups` | array | `{loop, criterionId, effort minimal, at, passages, latencyMs}` |
| `droppedForSafety` | int | G3 drops |
| `cacheKey`, `reusedFrom` | string or null | |

Cache docs hold `{keyParts, passages, brandBookVersion, createdAt, expiresAt (+24 h)}`; ignored after `expiresAt`; key includes `cacheEpoch`.

## 9. Run kinds (001 `runs`)

| Kind | Input | Result | Credits | Failure codes |
|---|---|---|---|---|
| `brand_book_validate` | `{versionId}` | `{versionId, status}` | 0 | `BRANDBOOK_FILE_INVALID`, `BRANDBOOK_UNSAFE_CONTENT`, `SYSTEM_RESTART` |
| `brand_book_activate` | `{versionId}` | `{versionId, status, probe {passed, total}}` | 0 | `BRANDBOOK_INDEX_FAILED`, `BRANDBOOK_PROBE_BELOW_MINIMUM`, `BRANDBOOK_INDEX_TIMEOUT` |
| `brand_book_reindex` | `{}` | `{state, probe}` | 0 | same as activate |

Progress steps via `run.progress`: `brandbook.validate.{files, pdf, rules, logos, screening}`, `brandbook.activate.{prepare, stage, sync, purge, probe, finish}`. New events (patch [run-event.brandbook.patch.json](contracts/run-event.brandbook.patch.json)): `brandbook.index_progress {itemsProcessed, itemsFailed, elapsedSeconds}`, `brandbook.probe_result {probeId, passed, rank, latencyMs}`, and for campaign runs `brand_knowledge.context {status, mode, citations, reused, droppedForSafety, brandBookVersion, fallback}` and `brand_knowledge.lookup {loop, criterionId, passages}`.

## 10. Run and result additions (006, additive)

Run doc `brand` pin: `{brandId, kitVersion, overlayVersion|null, brandBookVersion|null}`. `campaign_result.flags.brandKnowledgeDegraded` bool. Brief `enterprise.brandId` (brand or active sub-brand of the tenant; default the tenant's primary brand).

## 11. Usage ledger (001, additive kinds)

`brand_knowledge` `{runId, effort, kb, latencyMs, docs}`, `brand_ask` `{mode, model, inputTokens, outputTokens, reasoningTokens, toolCalls}`, `brandbook_index` `{runId, itemsProcessed}`. No question or answer text.

## 12. Audit entries (010 chain)

`brandbook.version_uploaded`, `brandbook.version_validated`, `brandbook.version_rejected`, `brandbook.version_activated`, `brandbook.activation_failed`, `brandbook.reindexed`, `brandbook.probes_updated`, `brand.draft_saved`, `brand.draft_submitted`, `brand.draft_approved`, `brand.draft_rejected`, `brand.version_published`, `brand.version_rolled_back`, `brand.subbrand_created`, `brand.subbrand_deactivated`; `target` = brand id plus version; `after` = diff summary entries (no file contents).

## 13. Blob layout (`ent-<tenantId>`, Indonesia Central)

```text
brandbook-uploads/<versionId>/{brand-book.pdf, brand-rules.md, logo-<lockup>-<color>.<png|svg>}
brandbooks/active/<brandSlug>.brand-book.v<n>.pdf
brandbooks/active/<brandSlug>.brand-rules.v<n>.md
brandbooks/archive/v<n>/<same names>
brandbooks/logos/v<n>/logo-<lockup>-<color>.<png|svg>
brandbooks/subbrands/<subSlug>/logos/v<n>/...
```

Shared `brandbooks` container: `platform/umkm-playbook/<topic>.<lang>.md` (repository files `infra/data/playbook/umkm/*.md`).

## 14. Configuration

- `services/api/config/tiers.yaml`: `enterprise.rubricLocks {maxLoops 3, onExhaustion escalate_to_human, passFloor 80, passCeiling 95, judgeEscalation always, weightMin 5, weightMax 40, legalMinWeight 20, ratioMin 0.5, ratioMax 0.8}`, `runKindPrices.{brand_book_validate, brand_book_activate, brand_book_reindex}: 0`.
- `services/api/config/brandbook/`: `limits.yaml` (file limits, rate limits, retrieval caps, timeouts), `queries.yaml` (Brand Knowledge and per-criterion lookup templates, ID and EN), `topics.yaml`, `rule_id_patterns.yaml`, `subbrand_allowlist.yaml`, `cobrand.yaml` (ranges and label keys).
- `infra/data/foundry/jr-brand-agent.instructions.md`, `infra/data/search/{ks-brandbooks.template.json, kb-brand.template.json, kb-brand.instructions.md, ks-umkm-playbook.json, kb-umkm-playbook.json}`.
- Demo: `infra/data/brandbooks/nusantara-prima/{nusantara-prima.brand-book.pdf, brand-rules.md, rubric.yaml, profile.json, probes.json, subbrand-prima-muda.json, logos/*}`.

## 15. Relationships

Tenant 1..1 Knowledge Registry (enterprise). Brand 1..n Brand Book Version (0..1 active). Brand 1..n Enterprise Brand Version; 0..1 Draft. Brand 0..10 Sub-brand; Sub-brand 1..n Overlay Version, 0..1 Draft. Enterprise Brand Version n..1 Brand Book Version. Run 0..1 BrandContext; BrandContext n..1 cache doc (by key). Knowledge Source 1..1 Tenant container folder; KB 1..1 Knowledge Source; Brand agent 1..1 KB MCP connection.
