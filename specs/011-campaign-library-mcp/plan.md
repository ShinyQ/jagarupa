# Implementation Plan: Campaign Library and MCP Server

**Branch**: `011-campaign-library-mcp` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/011-campaign-library-mcp/spec.md`

## Summary

Replace the empty 002 MCP server in `ca-jr-mcp` with JagaRupa's MCP server on `mcp==2.2.*` (stateless streamable HTTP, JSON responses, `x-api-key`, `allowed_hosts`) that publishes four flat tools: `find_similar_assets`, `list_campaigns`, `validate_channel_spec` (009 schema unchanged) and `save_asset` (never approves). The server is a thin, tenant-resolving facade: it authenticates the key, resolves the tenant from a short-lived ES256 tenant context token signed by the api through Key Vault (workflow class) or from a per-tenant key (connection class, used by the Foundry `jr-mcp` connection attached to `jr-playbook-agent` of 008, bound to `t-umkm-busari`, approval `always`), rate-limits, validates and sanitizes, and calls the api's internal tool service over the environment's internal network with its managed identity; the api runs the existing tenant-scoped services (003 find similar, 009 channel check, new `FinalAssetService` and `CampaignLibraryService`). The api gains an MCP client that does not import the `mcp` package (compatible with the Agent Framework `mcp<2` pin), used by the campaign workflow for `save_asset` in the save step and `find_similar_assets` for style memory, with in-process fallback, G3 screening on anything that reaches a model, a tool-list hash check, and OTel spans joined across api and mcp. The seller app gains the "Kampanye" campaign library (mobile-first, also on desktop: grid, filters, detail, "Mirip ini", "Pakai gayanya") and the Studio brief gains pinned style references and a style memory toggle, with library images of role `base` only ever sent to image engines.

## Technical Context

**Language/Version**: Python 3.12 (uv) for `services/mcp` and `services/api`; TypeScript 5 with Next.js 16 App Router and React 19 for web; JSON Schema 2020-12 and OpenAPI 3.1 for contracts.

**Primary Dependencies**: MCP server: `mcp==2.2.*` (`MCPServer`, `streamable_http_app`, `TransportSecuritySettings`), `starlette`, `uvicorn`, `httpx`, `azure-identity`, `azure-keyvault-keys` (public key fetch), `azure-keyvault-secrets` (tenant keys), `pyjwt[crypto]` (ES256 verify), `pyyaml`, `azure-monitor-opentelemetry`. Api: existing `agent-framework-core==1.19.0` (optional `MCPStreamableHTTPTool` for the Art Director, G3 function middleware from 006), `httpx` (plain MCP JSON-RPC client), `azure-keyvault-keys` (`CryptographyClient.sign` ES256), `azure-search-documents` and 003 query builder, `azure-cosmos`, `azure-ai-contentsafety` REST (`text:shieldPrompt`, 006 wrapper). Web: existing Next.js stack, `components/ui`, `components/data/data-table-shell.tsx`, `next-intl` messages from 001.

**Storage**: Cosmos `jr/assets` (HPK `/tenantId,/id`, 002): new `final_asset` docs (`fa-...`); 003 `library_asset` of kind `approved_campaign` gains campaign fields (010 writer). Cosmos `jr/runs`: read `campaign_result`, `composed_asset`; run doc gains `campaign.styleRefs`. `jr/audit` via 010 `AuditService`. AI Search `assets-idx` (Sweden Central): additive fields and kind `approved_campaign`; new entries of kind `final`. Key Vault `kv-jr-dev-*`: key `mcp-tenant-context-signer` (EC P-256), secrets `mcp-api-key` (002, workflow key) and `mcp-key-<tenantId>`. No new container or resource.

**Testing**: PR, no Azure: contract tests (four tool files lint plus published-schema equality via an in-process server, `tools.sha256`, token schema and examples, brief and event patches merged, OpenAPI snapshot diff for public and internal fragments, `approved` field absence), tenant resolution matrix, sanitizer table, rate limiter, cross-tenant suite for every tool and every campaign library operation (in-process with the 001 recording test doubles for Azure clients, research R20), i18n key parity, em dash check. Live on `dev` only (manual and merge to `main`): `scripts/mcp_live_check.py` cross-tenant matrix with the real server (no image generation), plus one assertion added to the 002 e2e happy path that the run trace has `mcp.server save_asset`.

**Target Platform**: `ca-jr-mcp` (0.5 vCPU / 1 GiB, min 1, max 1 on `dev`, external ingress, Indonesia Central), `ca-jr-api` (internal ingress, 1 replica), `ca-jr-web`; Foundry project `proj-jr-dev` (East US 2) connection `jr-mcp` attached to `jr-playbook-agent` (008); mid-range Android Chrome and iOS Safari (seller), desktop Chromium and Edge (seller app on desktop).

**Project Type**: Web application (Next.js at repo root, FastAPI in `services/api`, MCP server in `services/mcp`).

**Performance Goals**: read tools p95 under 1.5 s (workflow) and 3 s (connection, including Prompt Shields); `save_asset` p95 under 2 s; token signing at most once per 4 minutes per (tenant, run); "Kampanye" first page p95 under 2 s on 4G (24 cards, thumbnails via read links); "Mirip ini" p95 under 2 s.

**Constraints**: tenant only from the session (UI), token or key mapping (MCP), never from arguments; the MCP server has no direct data access; browser never calls FastAPI or the MCP server; flat schemas; no image bytes or links in tool outputs; no approved state from any tool; composed images never sent as style references; Foundry tool limit 100 s; SDK body limit 4 MiB; single api replica; no mock mode; quota-safe CI.

**Scale/Scope**: 7 user stories, 52 FRs (52 active, 0 removed by descope); 74 tasks; 4 MCP tools, 4 internal tool routes, 4 public api operations; screens: seller "Kampanye" list and detail, Studio brief style section; 1 new event type; 1 new Cosmos doc type; 14 index fields; 1 demo tenant (`t-umkm-busari`) plus one `dev` isolation test tenant and pilot testers; a few hundred approved assets per tenant.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | UI reads are Server Actions in `lib/actions/campaign-library/` via `internalFetch`; no new Route Handler; images through 001 per-blob read links (same justified interpretation as 003 to 010). The browser never calls the MCP server or FastAPI. The MCP server is not a BFF: it is a server-to-server integration surface for agents with external ingress mandated by 002 and conventions, and it holds no business logic (delegates to the api). api ingress stays internal; the MCP server reaches it inside the environment. No long work: tools answer within 10 s. | Pass (justified interpretation) |
| II | Tenancy From the Token | UI: tenant from session `TenantContext`. MCP: tenant from a verified api-signed token (workflow) or a key mapped to one tenant (connection); no tenant argument, `additionalProperties: false`, ambiguous callers refused; the api re-verifies and applies the Search `tenantId` filter (query builder refuses without it), Cosmos tenant partitions and blob path helper. Foreign ids behave like missing ids. Cross-tenant negative tests for all four tools and all library operations (PR and live). Rate limits per tenant. | Pass |
| III | Rules as Data, Code Before Models | Channel validation delegates to 009 packs; reason codes, labels, limits, allow-lists and style memory settings are YAML; no model call in any tool; no tier field or branch anywhere (UMKM only, constitution v2.0.0). | Pass |
| IV | Real Product Fidelity (Composite-Back) | Style references are auxiliary; the product cutout stays first in every reference set (006 FR-022); base images are guidance only and composite-back is unchanged. | Pass |
| V | Brand Guardian Order | No change to Guardian order; `save_asset` derives `ready_for_approval` or `needs_review` from the 007 final verdict, never passes silently, never approves; human approval (010) remains required: the seller's explicit download, ZIP or share action is the approval and is recorded before files are delivered. | Pass |
| VI | Exact Text Is Typeset, Never Generated | Only `base` role images (text-free, logo-free picked candidates) are ever sent as style references; composed images and logos are refused at admission and at picking (FR-043, SC-008 test). | Pass |
| VII | Anti AI-Slop by Construction | Library-first strengthened: style memory reuses the brand's approved look instead of generic prompts; no free prompt box added. UI: Fluent 2 pure flat, real campaign thumbnails, no sparkle icons, no gradients, honest labels ("Dari kampanye sebelumnya"). | Pass |
| VIII | Channel Packs Are the Output Contract | `validate_channel_spec` exposes the 009 service and packs unchanged; channel filters use catalog ids. | Pass |
| IX | Model and Cost Ceilings | No new model deployment; tool calls cost 0 credits; Prompt Shields and embeddings usage recorded in `usage_ledger`; the Art Director tool option is capped at 2 calls per candidate on the existing `chat` (Luna `xhigh`). | Pass |
| X | Observability and Auditability | Client, server and internal tool spans joined by trace context with `jagarupa.*` attributes (tenant, run, tool, caller class, error, fallback; no tier); metrics and alerts A15, A17, A18; audit entries `final_asset.saved`, `campaign.style_refs_used`, `safety.g3_dropped`, `mcp.tenant_key_rotated`; style references in the 010 asset audit record. | Pass |
| XI | Security and Privacy (UU PDP) | Managed identity for Key Vault, Search, Cosmos, Blob, Content Safety and the api hop; the only secrets are MCP API keys in Key Vault (workflow key and per-tenant keys, all "MCP x-api-key"); the tenant token uses a non-exportable Key Vault key (no secret). MCP identity loses direct data roles (least privilege). G3: workflow middleware plus server-side Prompt Shields for connection callers; outputs sanitized; `save_asset` unreachable by Foundry models; the single tenant key (`t-umkm-busari`) sits behind approval `always` on `jr-playbook-agent` and the 008 in-app client denies it, so no other tenant's seller can trigger it; tool list drift check. No personal data or links in tool outputs; data stays in Indonesia Central except already-disclosed Search (Sweden) and Content Safety (East US 2) processing. Demo: reads plus 006 run start only. | Pass |
| XII | Bahasa First, i18n From Day One | All library, Studio style section, reason labels and error copy in `messages/{id,en}.json` from the first commit; seller app mobile-first, also usable on desktop. Tool outputs carry codes and both caption languages, never UI copy. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | Tool schemas, token, internal and public OpenAPI fragments, final asset, brief and event patches, index fields, error codes frozen in Phase 1 (flat); PR contract, tenancy, cross-tenant, sanitizer and limiter tests without Azure; live checks and the e2e assertion on `dev` only, no image generation beyond the existing single e2e run; no mock mode. | Pass |
| XIV | Writing Style: No Em Dashes | Specs, copy, tool descriptions and code checked by the repo em dash check. | Pass |

Post-design re-check (after Phase 1): unchanged, all Pass. The justified interpretation for I (read links, and the MCP server as a server-to-server surface) and the inherited recording test doubles are recorded in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/011-campaign-library-mcp/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output (mcp/, OpenAPI fragments, schemas, patches, examples)
├── checklists/          # requirements.md, mcp-security-tenancy.md
└── tasks.md             # Phase 2 output (/speckit.tasks)
```

### Source Code (repository root)

```text
contracts/
├── mcp/{find_similar_assets,list_campaigns,save_asset,validate_channel_spec}.json, tools.sha256
├── campaign-library/{final-asset.v1,tenant-context-token.v1}.schema.json, examples/
├── campaign/campaign-brief.v1.schema.json        # + styleReferenceAssetIds, styleMemory
├── events/run-event.v1.schema.json               # + campaign.style_refs_selected
└── openapi/{api.snapshot.json, internal-tools.snapshot.json}

services/mcp/                                      # replaces the 002 minimal server
├── pyproject.toml  uv.lock  Dockerfile
├── config/{limits,tools}.yaml
├── app/
│   ├── main.py                  # Starlette app: /healthz, /mcp (MCPServer stateless JSON), middleware order
│   ├── settings.py
│   ├── auth/{keys.py, tenant_keys.py, token.py, caller.py}   # key classes, KV secrets refresh, ES256 verify, class resolution
│   ├── limits.py                # token buckets per tenant and class
│   ├── tools/{find_similar_assets,list_campaigns,validate_channel_spec,save_asset}.py
│   ├── api_client.py            # Entra token for API_AUDIENCE, internal tool calls, trace propagation
│   ├── sanitize.py
│   └── telemetry.py
├── scripts/export_tools.py      # dumps tools/list for contract tests
└── tests/{contract,auth,tenancy,limits,sanitize}/

services/api/
├── app/
│   ├── api/v1/campaign_library.py        # public routes (thin)
│   ├── api/internal/tools.py             # internal tool routes (thin), caller oid guard
│   ├── tenancy/tool_context.py           # ToolContext from internal headers, token re-verify
│   ├── mcp_client/{client.py, token_issuer.py, hash_check.py, fallback.py}
│   ├── campaign_library/{service.py, style_memory.py, final_assets.py, search.py, labels.py, screening.py, listener.py}
│   ├── campaign/executors/{references.py, save.py}   # 006 executors: style slots, save via MCP
│   ├── campaign/admission.py             # pin validation and base mapping
│   ├── library/approved.py               # 010 add_approved fills campaign fields
│   └── core/errors.py                    # + 011 codes
├── config/campaign_library.yaml
├── scripts/mcp_live_check.py
└── tests/{contract,campaign_library,mcp_client,tenancy}/

app/
└── (seller)/app/campaigns/{page.tsx, [campaignId]/page.tsx}
components/campaign-library/   # campaign-card, campaign-grid, campaign-filters, campaign-detail, similar-strip, reuse-style-button, empty-state
components/campaign/brief/style-references.tsx   # pins + memory preview + toggle (006 Studio)
lib/actions/campaign-library/  # campaigns, detail, similar, style-memory (Server Actions)
lib/demo/demo.config.ts        # + POST /api/v1/campaign-library/similar as read-equivalent
lib/nav/                       # "Kampanye" entries
messages/{id,en}.json          # campaignLibrary.*, studio.styleRefs.*, errors.*

infra/
├── modules/app/mcp.bicep      # max replicas 1, new settings
├── modules/security/keyvault-mcp.bicep   # signer key, tenant key secret placeholder, role assignments
├── data/search/assets-idx.json           # + campaign fields
├── hooks/postprovision.d/{33_campaign_index.py, 34_mcp_tenant_keys.py, 35_foundry_jr_mcp.py}
└── scripts/mcp-tenant-key.sh
docs/deployment/{00,04}-*.md, .agent/docs/{architecture,agents-and-tools}.md   # MCP architecture update
```

**Structure Decision**: Follow the 001 to 010 vertical slices. `services/mcp` stays a small, separate uv project (own lockfile with `mcp` 2.x). All domain logic lives in a new `campaign_library` slice of the api (plus small additive edits in the 006 executors, 003 index, 010 `add_approved`), reached by the UI through public routes and by the MCP server through internal routes. No shared Python package across the two services.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| Justified interpretation of I: images via per-blob read links; MCP server with external ingress outside the BFF | 001 to 010 precedent for read links; the MCP surface exists for Foundry Agent Service, which only reaches public endpoints (15, conventions) | Proxying every thumbnail through the BFF adds latency on 4G; an internal-only MCP server cannot be reached by Foundry Basic setup |
| Extra network hop mcp to api for every tool call | Keeps tenancy, search and channel checks in one implementation (constitution II) and removes data roles from an externally reachable identity | Direct data access duplicates tenant filters in two services and needs broad roles on `id-jr-mcp` |
| Additional Key Vault key and per-tenant key secrets | Workflow tokens must be unforgeable by holders of any MCP key; Foundry keys must be tenant-bound | One shared key cannot bind a Foundry connection to a tenant; an HMAC secret would add a non-MCP secret |
| Recording test doubles for Azure clients in PR cross-tenant tests | Constitution requires cross-tenant tests on every PR without Azure; doubles only record tenant filters and return fixture rows (inherited 001 practice) | Live-only tests would not run on PRs; this is not a runtime mock mode |
