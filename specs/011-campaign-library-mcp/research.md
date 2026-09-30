# Research: Campaign Library and MCP Server

All decisions below resolve the Technical Context of [plan.md](plan.md). Sources: `docs/research/technical/15-mcp-tools.md` (15), `14-multimodal-rag.md` (14), `12-agent-framework-and-service.md` (12), `13-guardrails-and-safety.md` (13), `11-foundry-iq.md` (11), `19-auto-brand-kit-and-umkm-flow.md` (19), `docs/deployment/00-conventions.md`, and features 001 to 010.

## R1. Server runtime: MCP SDK v2 in its own container

- **Decision**: `services/mcp` on Python 3.12 with `mcp==2.2.*` (`MCPServer`), `streamable_http_app(stateless_http=True, json_response=True)`, mounted at `/mcp` under a small Starlette app that also serves `/healthz`, run by uvicorn on port 8000 (002 Dockerfile). `TransportSecuritySettings(allowed_hosts=MCP_ALLOWED_HOSTS, allowed_origins=[])`.
- **Rationale**: Agent Framework 1.19 pins `mcp>=1.24,<2`, so the server cannot live in the api image (12, 15). Stateless JSON responses make any replica able to serve any call and remove server-to-client features we do not need. v2 DNS rebinding protection returns 421 unless the app host is allowed (15 risks).
- **Alternatives**: mount in FastAPI (lifespan wiring plus version clash); Azure Functions self-hosted MCP (preview, new tooling).

## R2. Thin server: all data access through the api internal tool service

- **Decision**: The MCP server does authentication, tenant resolution, schema validation, rate limiting, output sanitization and telemetry, then calls the api over the Container Apps internal network at `POST /internal/v1/tools/{tool}` with an Entra access token for `API_AUDIENCE` obtained with `id-jr-mcp` and headers `X-JR-Tool-Tenant`, `X-JR-Tool-Caller-Class`, `X-JR-Run-Id` (optional) and, for workflow calls, `X-JR-Tenant-Context` (the original token). The api accepts `/internal/v1/tools/*` only from object ids in the new setting `API_TOOL_CALLER_OIDS` (the MCP identity) and never accepts that identity on public routes; web's identity is refused on internal routes. The api builds a `ToolContext` (system actor `mcp:<callerClass>`, resolved tenant, run) and calls the existing services: 003 `LibraryService.find_similar`, the new `CampaignLibraryService`, 009 `ChannelCheckService.validate`, the new `FinalAssetService.save`.
- **Rationale**: one implementation of tenancy, search, storage and the channel check (constitution II "every data access tenant-scoped server-side", 003 FR-046 "reuse without reimplementing tenant filtering", 009 FR-045 "011 exposes it unchanged"); no shared package across two dependency sets; the MCP identity loses its direct data roles (least privilege). The extra hop is inside one environment (a few ms).
- **Alternatives**: direct data access from the MCP server with duplicated query builders (two tenant filters to keep in sync, broad roles on an externally reachable app); a shared Python package imported by both images (pulls Pillow, Search, Cosmos and 009 code into the MCP image and splits ownership).

## R3. Tenant context token (workflow calls)

- **Decision**: Compact JWS, `alg=ES256`, signed by the api with Key Vault key `mcp-tenant-context-signer` (EC P-256, non-exportable, in `kv-jr-dev-*`) using `CryptographyClient.sign` with `id-jr-api` (role Key Vault Crypto User on the key). Claims: `iss=jr-api`, `aud=jr-mcp`, `cls=workflow`, `tid` (tenant id), `run` (optional run id), `iat`, `nbf`, `exp` (iat + 300 s), `jti`; header `kid` = key version. The api caches one token per (tenant, run) and refreshes 60 s before expiry. The MCP server fetches the public key (JWK) for each `kid` with `id-jr-mcp` (Key Vault Crypto User on the key, used for `get_key` only), caches it, accepts current and previous version, refreshes once on an unknown `kid`, allows 30 s skew. The api re-verifies the forwarded token on the internal call (it holds the same public key).
- **Rationale**: the only secret stays the MCP API key (constitution XI); the verifier cannot mint tokens; Key Vault sign latency (tens of ms) is paid once per 4 minutes per run.
- **Alternatives**: HMAC secret shared by api and mcp (a new secret; whoever can read it can mint tokens for any tenant); Entra token for an MCP audience plus a trusted tenant header (standard, but the description requires a signed tenant token and the header would be trusted only by convention).

## R4. Tenant keys (connection calls)

- **Decision**: Key Vault secrets `mcp-key-<tenantId>` (64 hex chars; value may be a comma list during rotation). The MCP server reads the list of mapped tenants from setting `MCP_TENANT_KEY_SECRETS` (for `dev`: `t-umkm-busari`, plus the isolation test tenant B whose key is used only by the live check and never placed in a Foundry connection) and loads each secret at runtime with `id-jr-mcp` (not as Key Vault references, so rotation needs no new revision) (refresh every 5 minutes), building an in-memory map from SHA-256 of each key to tenant. The workflow key stays in `mcp-api-key` (002) and only `ca-jr-api` and `ca-jr-mcp` read it. Post-provision updates the `jr-mcp` Foundry connection (custom keys, credential name `x-api-key`) to `t-umkm-busari`'s key and attaches it to `jr-playbook-agent` (008) as MCP tool `server_label=jagarupa_campaigns`, `allowed_tools` = the three read tools, `require_approval=always`. The 008 in-app "Tanya aturan" client answers every `mcp_approval_request` for that label with `approve=false`, so the demo tenant's key is exercised only when a presenter approves calls in the Foundry portal and never on behalf of another tenant's seller. Script `infra/scripts/mcp-tenant-key.sh create|rotate|list <tenantId>` manages keys and writes the `mcp.tenant_key_rotated` audit entry through an operator call to the api.
- **Rationale**: a key visible to Foundry project members must only ever reach one tenant and read-only tools; runtime reads let rotation work without a revision. `jr-playbook-agent` is a shared (not per-tenant) agent, so the approval gate keeps the tenant-bound tool out of its in-app use.
- **Alternatives (descope 2026-09-30)**: drop the Foundry consumer and keep MCP for the workflow only (loses the visible Foundry MCP module in the demo); a second Foundry agent just for campaigns (one more agent to provision for one demo step).
- **Alternatives**: one JSON secret holding every mapping (single blast radius, harder rotation); Foundry project managed identity (preview connection types, no tenant binding).

## R5. Caller class policy

- **Decision**: Middleware order: size limit (SDK 4 MiB) > host check (SDK) > `x-api-key` (constant-time over hashes) > class resolution (workflow key needs `X-JR-Tenant-Context`; tenant key must not have it; both present or neither valid is 401) > rate limit > tool allow-list per class (connection: three read tools; workflow: all four) > schema validation (`additionalProperties: false`) > tool handler. Refusals: HTTP 401 `UNAUTHENTICATED`, 403-equivalent tool result `CALLER_NOT_ALLOWED`, 429 with `Retry-After`.
- **Rationale**: reject before any tool code (SC-002); `save_asset` never reachable from a Foundry-hosted model (15 excessive agency).

## R6. Flat tool schemas and the lint

- **Decision**: Frozen JSON files in `contracts/mcp/` are the source of truth: the server registers each tool with the frozen `inputSchema`, `outputSchema`, description and annotations loaded at startup, validates arguments against the frozen input schema (undeclared arguments refused as `BAD_ARGS`, since pydantic ignores extras by default) and validates its own output before returning. Handler code still uses plain typed parameters (no `Optional`, no unions, one `Literal` per enum, sentinel defaults) so SDK-generated schemas stay close to the contract; a PR test starts the server in process, calls `tools/list`, and compares each published `inputSchema` and `outputSchema` (normalized) with the frozen file, then runs the 002 lint (no `anyOf`, `allOf`, `oneOf`, `not`, type arrays, `null`). `validate_channel_spec` is copied byte-for-byte from 009 `contracts/mcp/validate_channel_spec.json`; its handler returns tool errors (`isError: true`, text `{"errorCode": ...}`) because its output schema is frozen without an error field.
- **Rationale**: Foundry rejects `anyOf` and multi-type properties (15); pydantic emits `anyOf` for `Optional` (verified in 15).

## R7. Workflow MCP client in the api

- **Decision**: `app/mcp_client/client.py`: a small `httpx.AsyncClient` JSON-RPC client for streamable HTTP in stateless JSON mode (`initialize` once per process with protocol `2025-11-25`, then `tools/call`), headers `x-api-key`, `X-JR-Tenant-Context`, `traceparent`, timeout 10 s, one retry on connect errors only. It does not import the `mcp` package, so it cannot conflict with the Agent Framework pin. For agent tool use (FR-024) the Art Director may receive Agent Framework `MCPStreamableHTTPTool(url, header_provider=..., allowed_tools=["find_similar_assets","list_campaigns"], approval_mode="never_require", load_prompts=False, request_timeout=10)` behind the 006 G3 function middleware, with the 006 per-candidate tool budget set to 2 calls. A startup check hashes `tools/list` (names plus schemas) and compares with `contracts/mcp/tools.sha256`; mismatch disables MCP use (fallback) and raises alert A17.
- **Rationale**: 15 verified a v1.30 client against the v2.2 server (protocol `2025-11-25`); a plain client keeps deterministic save and reference steps simple and testable; rug-pull check per 15 risks.
- **Alternatives**: always use `MCPStreamableHTTPTool` (needs an agent; overkill for deterministic calls); in-process calls only (no MCP in the trace, misses the module).

## R8. Fallback when MCP is unavailable

- **Decision**: `McpBackedServices` wraps the save and style-memory calls: on connect error, 5xx, timeout, 429 or disabled MCP, call the same `FinalAssetService.save` or `CampaignLibraryService.find_similar` in process with the run's `TenantContext`; set span attribute `jagarupa.mcp.fallback=true`; count metric `jr.mcp.fallbacks`. Alert A18 when more than 5 fallbacks in 15 minutes.
- **Rationale**: SC-011: MCP is a showcase and integration surface, never a single point of failure for runs.

## R9. Search queries

- **Decision**: Query builder extends 003's (refuses to run without the `tenantId` filter). Filters: `kind eq 'approved_campaign' and approvedRole eq 'composed'` (scope approved), 003 composition-eligible filter (scope library), `kind eq 'final'` (scope saved); plus `channelId`, `occasion`, `skuClusterId`, `campaignId ne`, `brandId` (style memory). Text: `search=queryText`, `vectorQueries=[{kind:"text", text, fields:"textVector", k: topK*3}]`, `queryType=semantic`, `semanticConfiguration=sem`. Asset: lookup source doc by id with the tenant filter (404-equivalent if absent), then `vectorQueries=[{kind:"vector", vector: imageVector, fields:"imageVector", k}, {kind:"text", text: source caption, fields:"textVector", k}]` fused by the service RRF, no semantic ranker; image vector missing: text only. Score normalized 0 to 1 (semantic reranker score / 4 or RRF normalized). Reason codes computed by comparing result and source fields (same SKU, channel, occasion, preset; vector rank contributor). Exclusions: source id, its duplicate group, same `campaignId` and `channelId` as the source.
- **Rationale**: 14 Q1 and Q2 (GA hybrid plus semantic, raw vector "more like this"); 003 FR-045 fallback.

## R10. Style memory ranking

- **Decision**: `StyleMemory.pick(ctx, brief, brand, n)` builds a query text from product name, occasion label, goal and preset labels (data, not user free text), runs scope approved restricted to `brandId`, maps each result to its sibling `base` entry (same `campaignId` and `candidateId`), drops pinned ones, and returns up to `2 - pins` base asset ids. Recency tie-break by `approvedAt`. Implemented once in the api; the workflow calls it through `find_similar_assets` (MCP) with the brand filter carried by the tool service from the run context (no brand argument).
- **Rationale**: synthesis L5 "top 2 approved assets as style refs"; constitution VI forbids composed images (logo, typeset text) as references, so only `base` entries are sent.

## R11. Final asset record and search entry

- **Decision**: New Cosmos document in `jr/assets` (HPK `/tenantId,/id`, 002) `type: final_asset`, id `fa-<ulid>`, idempotency by a unique `idempotencyKey` lookup (point read on deterministic id `fa-` + base32 of SHA-256 of `runId:composedAssetId`). Search entry of kind `final` pushed with the 003 index client (text fields from the composed asset's 007 description and campaign labels, vectors from 003's embed and Vision services at 0 credits with usage recorded); `indexed: false` returned when the push fails, repaired by the 003 reconciler extended to `final` entries. Approval state mirrored by a 010 decision listener (`approval.decided` domain event) that is the only writer of `approvalState`.
- **Rationale**: FR-020, FR-021, 010 FR-032.

## R12. Campaign library read model

- **Decision**: `CampaignLibraryService.list(ctx, filters, cursor)` reads `campaign_result` docs in `jr/runs` for the tenant partition with `approval = 'approved'` or with at least one `composed_asset.approved = true` (010 data), joined in memory with their approved composed assets (point reads, at most 50 per page). Keyset cursor `base64url(approvedAt|resultId)` signed with nothing (it only narrows within the tenant partition; tampered cursors cannot escape it). Labels: `productName` plus localized occasion and goal labels; product name sanitized and truncated to 80 chars. Detail adds scores (007) and the approver role (010 decisions, always `owner`).
- **Rationale**: primary records are the truth (003 FR-029); the grid works when Search is down.

## R13. Index field additions

- **Decision**: Additive fields in `infra/data/search/assets-idx.json` via a post-provision extension step `33_campaign_index.py`: `campaignId`, `runId`, `candidateId`, `composedAssetId`, `channelId`, `occasion`, `goal`, `brandId`, `presetId`, `approvedAt`, `finalScore`, `approvalState`, `approvedRole`, `campaignLabel` (searchable); `kind` values gain `approved_campaign` (010 entries). 010's `library.add_approved` is extended to fill them (T-task on 010 code).
- **Rationale**: 003 FR-026 pattern (no recreate).

## R14. G3 screening on both paths

- **Decision**: Workflow path: the 006 G3 middleware (`guardrails/tool_output.py`) is registered for the MCP tool names and for outputs of the deterministic client that feed a prompt (captions used by the Art Director); deterministic save results carry no free text to a model. Connection path: the api tool service runs `text:shieldPrompt` with result captions and labels as `documents` (up to 5 documents and 10K characters per call, chunked), drops attacked items and returns `droppedForSafety`; on screening failure it withholds free-text fields (empty strings) and returns ids only. `jr-playbook-agent` gets `jr-guardrail` with tool call and tool response controls (preview) through 008's agent definition; this feature supplies the tool attachment and approval gate.
- **Rationale**: 13: Foundry agent guardrails do not cover in-process agents, and in-process middleware does not cover Foundry-hosted agents.

## R15. Rate limiting

- **Decision**: In-memory token buckets in the MCP server keyed `(tenantId, callerClass, bucket)` with buckets `read` and `save`, plus a replica bucket; values in `services/mcp/config/limits.yaml`. `ca-jr-mcp` scale set to min 1, max 1 on `dev` (Bicep parameter change in 002's module) so limits are exact.
- **Rationale**: FR-029; APIM `rate-limit-by-key` is the pilot path (15).

## R16. Telemetry

- **Decision**: `azure-monitor-opentelemetry` in both apps (002 settings). api client span `mcp.client {tool}` (kind CLIENT) inside the executor span; server span `mcp.server {tool}` (kind SERVER) with context extracted from `traceparent`; internal tool span in api `tools.{tool}`. Attributes per FR-030; also `gen_ai.tool.name` for GenAI semconv. Metrics: `jr.mcp.calls`, `jr.mcp.errors{code}`, `jr.mcp.refusals{reason}`, `jr.mcp.g3_drops`, `jr.mcp.latency`. Alerts: A15 kept, A17 tool list drift, A18 fallback burst.
- **Rationale**: constitution X; synthesis "MCP call in trace".

## R17. Campaign library UI

- **Decision**: Routes `app/(seller)/app/campaigns/{page,[campaignId]/page}.tsx` (mobile-first, also used on desktop; no separate console); Server Actions in `lib/actions/campaign-library/` calling the new public api routes `GET /api/v1/campaign-library/campaigns`, `GET .../campaigns/{campaignId}`, `POST .../similar` (read operation with a body), `GET .../style-memory/preview`. Components in `components/campaign-library/` (campaign-card, campaign-grid using `data-table-shell` for wide screens, filter-sheet, similar-strip, reuse-button, style-ref-picker). Studio brief gets `style-references` section (pins plus memory preview, toggle). Nav entries "Kampanye" (seller bottom nav via library tab switcher "Foto | Kampanye" to keep 5 nav items; side menu on desktop). All copy in `messages/{id,en}.json` under `campaignLibrary.*`.
- **Rationale**: 001 BFF convention (Server Actions default, no new Route Handler), 003 UI patterns, design system rules.

## R18. Demo policy

- **Decision**: No new demo allowlist entries are needed: library operations are reads (the similar search is a POST, added to the read-equivalent list in `lib/demo/demo.config.ts` as `POST /api/v1/campaign-library/similar`), and "Pakai gayanya" uses the 006 run start already allowed. Demo library content comes from real approved runs made before the demo.
- **Rationale**: constitution XI read-mostly demo; 010 SC-005 (no seeded approvals).

## R19. Error codes

- **Decision**: MCP `errorCode` values: `""`, `BAD_ARGS`, `ASSET_NOT_FOUND`, `NOT_FOUND`, `NOT_ELIGIBLE`, `CALLER_NOT_ALLOWED`, `RATE_LIMITED`, `SEARCH_UNAVAILABLE`, `STORAGE_ERROR`, `TIMEOUT`, `INTERNAL`. HTTP-level: 401 `UNAUTHENTICATED`, 421 host, 413 size, 429 rate. api error codes: `CAMPAIGN_LIBRARY_NOT_FOUND` (404), `STYLE_REF_NOT_ELIGIBLE` (422, `{assetId, reason}`), `STYLE_REF_LIMIT` (422), `SEARCH_UNAVAILABLE` (503), `TOOL_CALLER_FORBIDDEN` (403, internal), `TENANT_CONTEXT_INVALID` (401, internal).
- **Rationale**: 001 error envelope; typed codes over free text (15).

## R20. Tests (minimal, per constitution XIII)

- **Decision**: PR, no Azure: schema lint and published-schema equality, tools hash; tenant resolution matrix (keys, token cases, ambiguous caller, class allow-list); approved-flag refusal; cross-tenant suite for four tools through the MCP app in process with the api tool service in process and fake Azure clients limited to recording tenant filters (the 001 test fixture practice, not a runtime mock mode); campaign library cross-tenant tests for list, detail, similar, style memory preview, brief pin validation, read links; sanitizer table test; rate limiter test. Live on `dev` (manual and on merge): `scripts/mcp_live_check.py` runs the cross-tenant matrix against the real server with no image generation; the 002 e2e happy path gains one assertion that the run trace contains `mcp.server save_asset`.
- **Rationale**: FR-051, FR-052; quota-safe.
