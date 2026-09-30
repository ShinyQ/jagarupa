# Data Model: Campaign Library and MCP Server

All documents live in Cosmos database `jr` (Indonesia Central) with hierarchical keys `/tenantId`, `/id` (002). `tenantId` is set only from the resolved tenant (session `TenantContext` or MCP `ToolContext`) and never appears in api responses or MCP outputs. Ids use ULIDs.

## 1. Final Asset (`jr/assets`, `type: final_asset`, id `fa-<base32(sha256(runId:composedAssetId))[0:26]>`)

| Field | Type | Notes |
|---|---|---|
| `tenantId` | string | partition, from context |
| `brandId` | string | from the run (004) |
| `runId`, `campaignId` | string | 006 run and result (`cr-...`) |
| `composedAssetId`, `candidateId` | string | 009 `ca-...`, 006 `cand-...` |
| `channelId`, `occasion`, `goal` | string | from 009 and the brief |
| `skuClusterId`, `productNameAtSave` | string | 003 SKU, sanitized name (<= 80) |
| `presetId` | string | 006 shot spec preset |
| `scores` | object | `{brand 0..100, slop 0..100, finalPassed bool}` from the 007 final verdict |
| `flags` | array of string | rule ids of open MAJOR findings, `slop_below_pass`, `safety_sev2` |
| `reviewStatus` | enum | `ready_for_approval`, `needs_review` (derived, FR-020) |
| `approvalState` | enum | `pending_approval`, `in_review`, `awaiting_signoff`, `changes_requested`, `approved`, `rejected`, `withdrawn` (010 states); written only by the 010 decision listener |
| `styleRefs` | array | `{assetId, source pinned|memory|library_fallback, rank}` copied from the run |
| `idempotencyKey` | string | `runId:composedAssetId` |
| `version` | int | 1, incremented only on re-save after a 009 re-compose (new content hash) |
| `contentHash` | string | 009 file hash |
| `savedVia` | enum | `mcp`, `in_process` (fallback) |
| `indexed`, `indexedAt` | bool, datetime | search entry state |
| `createdAt`, `updatedAt`, `_etag` | | optimistic concurrency |

Validation: composed asset must exist in the tenant, `status == composed`, have `finalVerdictRef`, and belong to a non-replay run; otherwise `NOT_ELIGIBLE` or `NOT_FOUND`. No field named `approved`; request schemas have no approval field.

State: (none) > saved (`reviewStatus` fixed at save) ; `approvalState` follows 010 transitions only.

## 2. Search entries (`assets-idx`)

| Kind | Writer | Role | Used by |
|---|---|---|---|
| `library` | 003 | n/a | scope `library` (composition-eligible only) |
| `final` | 011 `save_asset` | n/a | scope `saved` |
| `approved_campaign` | 010 `library.add_approved` (extended by 011) | `composed` or `base` | scope `approved` (role `composed`), style memory (maps to `base`) |

New additive fields: [contracts/assets-idx.campaign-fields.json](contracts/assets-idx.campaign-fields.json). Every query carries `tenantId eq '<resolved>'` injected by the query builder (003 FR-027).

## 3. Approved Campaign Asset (003 `library_asset`, `kind: approved_campaign`, extended)

Additive fields on the 003 record and its search entry: `approvedRole` (`composed` | `base`), `campaignId`, `runId`, `candidateId`, `composedAssetId` (composed role only), `channelId`, `occasion`, `goal`, `brandId`, `presetId`, `approvedAt`, `finalScore`. Created only by 010; consent status `not_applicable` unless the base image came from a people library asset (then inherited). Deleting follows 003 FR-037.

## 4. Campaign (read model, not stored)

`{campaignId, runId, brandId, label, goal, occasion, skuClusterId, productName, channelIds[], approvedAssetCount, approvedAt, bestFinalScore, coverAssetId, assets: [{assetId (composed role), baseAssetId, channelId, finalScore, width, height}], approverRoles[]}` built from 006 `campaign_result`, 009 `composed_asset` (`approved == true`), 010 request decisions (role only, always `owner`) and the `approved_campaign` library entries.

## 5. Tenant Context Token (not stored)

Compact JWS per [contracts/tenant-context-token.v1.schema.json](contracts/tenant-context-token.v1.schema.json): header `{alg: ES256, kid, typ: "jr-tct+jwt"}`, claims `{iss: "jr-api", aud: "jr-mcp", cls: "workflow", tid, run?, iat, nbf, exp (<= iat + 300), jti}`. Held in api memory only, cached per (tenant, run) until 60 s before expiry.

## 6. Tenant Key Mapping (Key Vault, not Cosmos)

Secret `mcp-key-<tenantId>` (value: 1 or 2 comma-separated 64-hex keys), tags `{tenantId, rotationWindowEnd, createdBy}`. MCP setting `MCP_TENANT_KEY_SECRETS` lists mapped tenant ids. In memory: `{sha256(key) -> tenantId}` refreshed every 5 minutes.

## 7. Brief additions (006 `campaign-brief.v1`, additive)

`styleReferenceAssetIds` (array, 0 to 2, `^la-[0-9A-Za-z]{10,40}$`, approved campaign assets of role `composed` or `base` of the brief's brand; admission maps each to its `base` sibling) and `styleMemory` (bool, default true). See [contracts/campaign-brief.v1.patch.json](contracts/campaign-brief.v1.patch.json).

## 8. Run additions (006 run doc)

`campaign.styleRefs: [{assetId, source, rank, score}]` set by reference picking; the 006 `references` array entries with role `style` carry `source`. New event type `campaign.style_refs_selected` ([contracts/run-event.campaign-library.patch.json](contracts/run-event.campaign-library.patch.json)).

## 9. Audit entries (`jr/audit`, via 010 `AuditService`)

- `final_asset.saved`: `{finalAssetId, composedAssetId, runId, reviewStatus, savedVia, actor: "mcp:workflow" | "system:in_process"}`.
- `campaign.style_refs_used`: `{runId, refs: [{assetId, source}]}`.
- `safety.g3_dropped` (006 action, reused): `{runId?, tool, itemId, callerClass}`.
- `mcp.tenant_key_rotated`: `{tenantId (own tenant), keyVersion, rotationWindowEnd, actor (operator)}`.

## 10. Configuration (data, not code)

- `services/mcp/config/limits.yaml`: `{workflow: {readPerMin: 120, savePerMin: 30}, connection: {perMin: 30}, replicaPerMin: 600}`.
- `services/mcp/config/tools.yaml`: allow-list per caller class, per-tool timeout 10 s, output text limits.
- `services/api/config/campaign_library.yaml`: `{similarTopKMax: 12, styleMemory: {defaultOn: true, maxRefs: 2}, reasonCodes: [...], labels: {occasion, goal}}` (labels as i18n keys).
- `services/api/config/tools.sha256`: hash of the frozen tool list.

## 11. Additive changes to earlier features

- 002: `ca-jr-mcp` max replicas 1 on `dev`; settings `MCP_TENANT_KEY_SECRETS`, `MCP_SIGNER_KEY_ID`, `INTERNAL_API_URL` (api internal URL), `API_AUDIENCE` on mcp; `API_TOOL_CALLER_OIDS`, `MCP_SIGNER_KEY_ID` on api; Key Vault key `mcp-tenant-context-signer`; secret `mcp-key-t-umkm-busari`; role matrix: add api and mcp Key Vault Crypto User on the key, mcp Secrets User on `mcp-key-*`; remove mcp M1 to M5 data roles (no direct data access). `jr-mcp` connection points at the tenant key and is attached to `jr-playbook-agent` (008) with approval `always`.
- 008: the in-app "Tanya aturan" client denies every MCP approval request for server label `jagarupa_campaigns`.
- 003: index fields and `kind` value `approved_campaign`; reconciler covers `final` and `approved_campaign`.
- 006: brief patch, style slot filling (FR-042), G3 middleware registered for MCP tools, save step calls `save_asset` before the 010 approval request.
- 010: `library.add_approved` fills the campaign fields; decision listener updates `final_asset.approvalState`.
