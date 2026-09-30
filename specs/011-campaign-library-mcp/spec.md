# Feature Specification: Campaign Library and MCP Server

**Feature Branch**: `011-campaign-library-mcp`

**Created**: 2026-09-30

**Status**: Draft

**Input**: User description: "Campaign library and MCP server. Separate Container App on MCP SDK v2 (mcp 2.2), stateless streamable HTTP, x-api-key auth plus allowed_hosts, flat JSON schemas with no anyOf (contract lint), tools: find_similar_assets (hybrid + semantic + image vector over assets-idx, tenant filter), list_campaigns (approved past campaigns with filters), validate_channel_spec (delegates to 009 channel packs), save_asset (stores final asset + index doc; never sets approved). tenant_id resolved only from server context: for workflow calls a signed short-lived tenant context token issued by api (never a tool argument); for the Foundry jr-playbook-agent connection a per-tenant key mapping. Workflow client in api (compatible with Agent Framework's mcp<2 pin via HTTP client), G3 middleware screening tool outputs with Prompt Shields, rate limits, OTel spans showing MCP calls in trace. In-app campaign library UI: approved campaigns grid, filters by channel/occasion/SKU/date, 'more like this', reuse as style reference in a new brief, style memory (top 2 approved as refs). Registration as Foundry project connection jr-mcp. Cross-tenant tests for every tool. Out of scope: Foundry IQ KB (008)."

## Overview

Every campaign a seller approves becomes reusable brand memory. This feature turns approved work into a **campaign library** that people browse in the app and that agents reach through JagaRupa's own **MCP server**, the visible "MCP tools with guardrails" module of the hackathon story (synthesis L6, section 4 "Campaign library + find similar", Must).

Two audiences use the same data through the same tenant-scoped services:

- **People** (the seller, on the phone or on desktop) open "Kampanye" to see approved campaigns as a grid, filter by channel, occasion, product and date, open "Mirip ini" (more like this) on any approved asset, and reuse an approved campaign's look as a style reference in a new brief. The Studio also remembers the brand's approved look automatically ("style memory": the top 2 approved campaign images most similar to the new brief are offered as style references).
- **Agents** call four MCP tools: `find_similar_assets`, `list_campaigns`, `validate_channel_spec` and `save_asset`. The campaign workflow in the api calls them through an HTTP client that is compatible with the Agent Framework pin on the older MCP client library; the Foundry prompt agent `jr-playbook-agent` (008, the UMKM playbook agent) calls the read-only tools through the Foundry project connection `jr-mcp`, bound to the demo tenant `t-umkm-busari` and gated by per-call approval so only a presenter in the Foundry portal can run them (the in-app "Tanya aturan" panel of 008 denies them). MCP calls appear as spans inside the run trace.

The MCP server is a separate container app (`ca-jr-mcp`, provisioned by 002 with an empty tool list) that never trusts a tenant from a tool argument: workflow calls carry a short-lived tenant context token signed by the api, and Foundry connection calls are mapped to exactly one tenant by their key. `save_asset` stores a final asset record and its search entry but can never mark anything approved (010 FR-032). Tool outputs that reach a model are screened for indirect prompt injection (guardrail layer G3).

Depends on: feature 001 (tenancy from the session, `TenantContext`, roles, caller trust between web and api, error envelope, audit writer, usage ledger, i18n, seller PWA shell, demo policy in `internalFetch`), 002 (`ca-jr-mcp` with external ingress, `x-api-key` from Key Vault secret `mcp-api-key`, `MCP_ALLOWED_HOSTS`, `id-jr-mcp`, `/healthz`, MCP schema lint in CI, Foundry connection `jr-mcp` created by post-provision, telemetry service name `jr-mcp`), 003 (library assets, the internal find-similar service with tenant filtering, composition eligibility, `assets-idx` with the `kind` field, read links), 005 (image engine reference limits), 006 (brief, reference picking with up to 2 style references, G3 function middleware, campaign result `cr-...`, run timeline, save hook), 007 (final gate verdicts and scores), 008 (`jr-playbook-agent` in Foundry and the in-app "Tanya aturan" client that invokes it), 009 (`composed_asset` records and blobs, `validate_channel_spec` service with its frozen flat request and response schema), 010 (approval states, `composed_asset.approved`, `library.add_approved` creating `approved_campaign` library entries for the approved composed asset and its picked base candidate, audit chain, "no approved except by a human").

Sources of truth: `docs/research/technical/15-mcp-tools.md` (server, transport, auth, contracts, security), `14-multimodal-rag.md` (hybrid, semantic and image vector queries, style references), `12-agent-framework-and-service.md` (Agent Framework 1.19 pins `mcp<2`, MCP from the workflow), `13-guardrails-and-safety.md` (G3 middleware, Prompt Shields, Foundry agent guardrails), `11-foundry-iq.md` (Foundry project connections and prompt agents), `business/08-differentiation.md` and `99-synthesis.md` (campaign library, find similar, style memory, L5, L6, L7), `19-auto-brand-kit-and-umkm-flow.md` (tenant only from server context), `docs/deployment/00-conventions.md` (`ca-jr-mcp`, `id-jr-mcp`, `mcp-api-key`, `jr-mcp`, `jr-playbook-agent`, `assets-idx`).

### Terms

- **Campaign**: one approved campaign result (`cr-...`, 006) and its approved composed assets (009, 010). Results with no approved asset are not in the campaign library.
- **Approved campaign asset**: a 003 library entry of kind `approved_campaign` created by 010 when a human approves. It has a role: `composed` (the final asset with typeset text and logo, for display and "Mirip ini") or `base` (the picked base candidate, text-free and logo-free, the only form ever sent to an image engine as a style reference).
- **Final asset**: the record `save_asset` stores for one composed asset at the end of a run (`fa-...`), with its campaign metadata, review status (`ready_for_approval` or `needs_review`) and its search entry of kind `final`. It is never approved by this feature; its approval state mirrors 010 decisions.
- **Style reference**: an image sent to the image engine to guide palette, light and composition (006 FR-022, at most 2 per candidate).
- **Style memory**: automatic selection of up to 2 style references from the brand's approved campaign assets most similar to the new brief.
- **Caller class**: `workflow` (the api campaign workflow, uses the shared workflow key plus a tenant context token) or `connection` (a Foundry project connection or another MCP client, uses a per-tenant key).
- **Tenant context token**: a short-lived, signed statement issued by the api that names one tenant (and optionally one run) for workflow calls to the MCP server.
- **Tenant key**: an MCP API key that maps to exactly one tenant, used by a Foundry project connection.
- **G3 screening**: schema validation plus Prompt Shields document screening of tool output before any model sees it, with document delimiters (13, 006 FR-048).

## Clarifications

### Session 2026-09-30

- Q: How is the tenant context token for workflow calls signed and verified? → A: With an asymmetric, non-exportable signing key held in the existing Key Vault: the api signs through its managed identity, the MCP server verifies with the key's public part; tokens live at most 5 minutes, are bound to the MCP audience, the caller class `workflow`, the tenant and optionally the run; no new shared secret is created (assumed, pending user review).
- Q: How are Foundry connection keys mapped to tenants and what may they do? → A: One key per mapped tenant, each stored as its own Key Vault secret with a dual-key rotation window; the `jr-mcp` connection is bound to `t-umkm-busari` (the demo tenant; binding updated by the 2026-09-30 descope, see below); connection keys may call only the read-only tools (`find_similar_assets`, `list_campaigns`, `validate_channel_spec`), `save_asset` is refused, and the shared workflow key is never placed in a Foundry connection (assumed, pending user review).
- Q: How does style memory combine with style references the user picks? → A: On by default for every new brief with a visible toggle; user-picked approved campaign references (at most 2) fill the style slots first, remaining slots are filled by style memory (the brand's approved base images most similar to the brief), and when the brand has no approved campaigns the 006 rule (best on-brand library photos) applies; the timeline and result say which references were used and why (assumed, pending user review).
- Q: What rate limits apply to MCP calls? → A: Per tenant and caller class: workflow 120 read calls and 30 `save_asset` calls per minute; connection 30 calls per minute; plus 600 calls per minute per server replica overall; excess calls are refused with a retry hint and never queued (assumed, pending user review).
- Q: Which assets can `find_similar_assets` return? → A: A `scope` argument with a single enum: `approved` (default, approved campaign assets of role `composed`), `library` (003 library assets that are composition-eligible), `saved` (the tenant's own final assets in any review state); every scope is tenant-filtered and excludes deleted, quarantined, safety-flagged and hidden duplicate items (assumed, pending user review).

### Session 2026-09-30 (descope)

- Q: Does the campaign library or the MCP server serve banks or an enterprise tier? → A: No. UMKM only: no bank tenant, no separate desktop console (the seller app also works on desktop), no bank roles (tenant `owner` is the only role), no brand filter for multi-brand tenants, and no `tier` field in the tenant context token, spans or contracts.
- Q: Which Foundry agent uses the `jr-mcp` connection now that `jr-brand-agent` (012) is removed? → A: `jr-playbook-agent` (008). The `jr-mcp` connection stays registered and attached to it with the three read-only tools, bound by tenant key to `t-umkm-busari`, with approval `always`; the 008 in-app "Tanya aturan" client denies every campaign tool approval, so only a presenter in the Foundry portal runs campaign tools. The workflow keeps using MCP for save and style memory.
- Q: Which tenants prove isolation now that `t-bank-nusantara-prima` is removed? → A: `t-umkm-busari` (tenant A, holds the connection key) and a second UMKM test tenant on `dev` (tenant B, auto-created by the first sign-in of an allowlisted Entra test account); PR tests use two fixture tenants.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The campaign workflow saves final assets and finds style references through MCP, visible in the trace (Priority: P1)

When Bu Sari's campaign run reaches the save step, the workflow calls `save_asset` on the MCP server once per composed asset. Each call stores a final asset record with the campaign metadata and a search entry, returns `ready_for_approval` or `needs_review`, and never marks anything approved. Earlier in the same run, reference picking asks `find_similar_assets` for the brand's approved campaign images most similar to the brief (style memory). An operator opening the run trace sees the MCP client spans in the api and the matching server spans in `jr-mcp` under the same trace, with tool name, caller class, tenant, run, result count, error code and latency, but no free text.

**Why this priority**: This is the "MCP call in trace" moment of the demo (synthesis section 8, day 2 AM) and the only path by which run outputs become a searchable campaign library before approval.

**Independent Test**: on `dev`, start one UMKM run for `t-umkm-busari`, let it finish, then check that each composed asset has one final asset record and one `final` search entry with review status and no approved flag, that repeating the save with the same idempotency key returns the same record, and that the run trace shows `find_similar_assets` and `save_asset` client and server spans.

**Acceptance Scenarios**:

1. **Given** a run whose final gate passed for 3 composed assets, **When** the save step runs, **Then** the workflow calls `save_asset` 3 times with the workflow key and a tenant context token for that tenant and run, and each call returns `ok`, a final asset id, the campaign id and status `ready_for_approval`.
2. **Given** a composed asset flagged by the final gate (open MAJOR finding, Slop below pass mark or safety severity 2), **When** it is saved, **Then** the returned status is `needs_review`, and the flags are recorded on the final asset.
3. **Given** a `save_asset` call is retried with the same idempotency key, **When** the server receives it, **Then** it returns the same final asset id and version without creating a second record or search entry.
4. **Given** any `save_asset` request, including one crafted with an extra `approved: true` or `status: approved` argument, **When** it is processed, **Then** the request is refused as invalid arguments and no stored record or search entry is ever approved by this path.
5. **Given** a brand with 5 approved campaigns, **When** reference picking runs with style memory on, **Then** the workflow calls `find_similar_assets` with scope `approved`, receives at most the requested number of results for the same tenant only, and uses the base images of the top 2 as style references.
6. **Given** the MCP server is unreachable or refuses with a server error for 10 seconds, **When** the save or reference step needs it, **Then** the workflow completes the step through the same tenant-scoped services in process, the timeline shows no failure to the seller, and the trace records the fallback.
7. **Given** a completed run, **When** the operator queries the trace, **Then** the MCP client span (api) and server span (mcp) share one trace id with the run span, and carry `jagarupa.tenant`, `jagarupa.run`, the tool name, caller class, error code and latency.

---

### User Story 2 - Every tool is tenant-isolated and authenticated (Priority: P1)

A security reviewer verifies that no tool can reach another tenant's data. Calls without the right key are refused before any tool runs; workflow calls without a valid tenant context token are refused; a connection key only ever sees its own tenant; tool schemas have no tenant argument, and a tenant-like argument is rejected. The same cross-tenant negative suite runs on every pull request (in process) and against `dev` (live).

**Why this priority**: Constitution II; the MCP server has external ingress and is reachable by Foundry, so it is the most exposed tenant boundary in the system.

**Independent Test**: with data for `t-umkm-busari` (tenant A) and a second UMKM test tenant (tenant B), call each of the four tools as tenant A (workflow token for A, and the connection key of A) with ids, filters and search text that point at tenant B, and confirm every call returns no B data (not found or empty), and that requests with a missing key, wrong key, missing token, expired token, token for another audience, wrong host or tenant-like argument are refused.

**Acceptance Scenarios**:

1. **Given** a request without `x-api-key` or with a wrong key, **When** it reaches the MCP endpoint, **Then** it is refused with 401 before any tool code runs, and the health endpoint stays reachable without a key.
2. **Given** a request whose Host header is not in the allowed hosts, **When** it arrives, **Then** it is refused (421) even with a valid key.
3. **Given** the workflow key without a tenant context token, or with a token that is expired, not yet valid, signed by another key, for another audience or of another caller class, **When** any tool is called, **Then** it is refused with an authentication error and no data is returned.
4. **Given** a tenant key mapped to tenant A, **When** it calls `find_similar_assets` with the id of a tenant B asset, **Then** the result is `ASSET_NOT_FOUND` with no hint that the asset exists.
5. **Given** any tool, **When** a caller adds a `tenantId`, `tenant_id` or any undeclared argument, **Then** the call is refused as invalid arguments.
6. **Given** a tenant key, **When** it calls `save_asset`, **Then** the call is refused as not allowed for the caller class, and nothing is stored.
7. **Given** a tenant key and a tenant context token in the same request, **When** it arrives, **Then** it is refused (ambiguous caller) rather than choosing one.
8. **Given** tenant A's workflow token, **When** `validate_channel_spec` is called with an image reference that resolves to tenant B storage or uses path traversal, **Then** it is refused as not found.
9. **Given** tenant A is suspended, **When** any caller class calls a tool for A, **Then** the call is refused.

---

### User Story 3 - People browse the approved campaign library with filters (Priority: P1)

Bu Sari taps "Kampanye" and sees her approved campaigns as a grid of cover images with product name, occasion, channels and approval date. She filters by channel ("Shopee"), occasion ("Harbolnas 12.12"), product and date range, opens one campaign to see all its approved assets per channel, and can open the campaign's audit record from the detail. The same screen works on desktop.

**Why this priority**: The campaign library is a Must feature (synthesis section 4) and the visible payoff of approval.

**Independent Test**: approve 3 campaigns for a demo tenant (different channels, occasions and products), open "Kampanye" on the phone and on desktop, apply each filter alone and combined, and confirm the grid shows exactly the matching approved campaigns, newest first, with no campaign of another tenant and no unapproved results.

**Acceptance Scenarios**:

1. **Given** approved and unapproved results, **When** the user opens "Kampanye", **Then** only campaigns with at least one approved composed asset appear, newest approval first, each card showing the cover image, product name, occasion, channel badges, number of approved assets and approval date.
2. **Given** filters for channel, occasion, product and an approval date range, **When** they are combined, **Then** the grid shows only campaigns matching all of them, with a count, and clearing filters restores the full list.
3. **Given** a tenant with more than one page of campaigns, **When** the user scrolls or pages, **Then** further campaigns load without duplicates or gaps.
4. **Given** a tenant with no approved campaign yet, **When** the user opens "Kampanye", **Then** an empty state explains that approved campaigns appear here and offers one action to create a campaign in the Studio.
5. **Given** a campaign, **When** the user opens it, **Then** the detail shows each approved asset per channel, the brief summary (goal, occasion, product, channels), the final scores, the approval date and approver role, and for the tenant owner a link to the 010 audit record.
6. **Given** the seller surface on a mid-range phone on 4G, **When** "Kampanye" opens, **Then** the first page of thumbnails is usable within 2 seconds and every control is reachable with the thumb.

---

### User Story 4 - "Mirip ini", reuse as style reference and style memory (Priority: P2)

From any approved asset Bu Sari taps "Mirip ini" and sees up to 12 of her approved campaign assets that look or read most alike, each with reasons such as "produk sama" or "visual mirip". On one she taps "Pakai gayanya" (reuse as style reference): the Studio opens a new brief with that campaign's look pinned as a style reference. In any new brief, the toggle "Pakai gaya kampanye yang disetujui" is on by default, and the Studio shows which approved campaigns will guide the look.

**Why this priority**: Style memory makes each new campaign more on-brand than the last (differentiation 08, synthesis L5) and gives "find similar" a visible use.

**Independent Test**: with at least 3 approved campaigns for one brand, run "Mirip ini" on one asset and check results and reasons, then reuse one as a style reference, start a run, and confirm the run's reference set contains that campaign's base image first, then one style memory image, and never a composed image with text or logo.

**Acceptance Scenarios**:

1. **Given** an approved asset, **When** the user taps "Mirip ini", **Then** up to 12 approved campaign assets of the same tenant are shown, excluding the asset itself and other assets of the same campaign and channel, ranked by combined visual and descriptive similarity, each with at least one reason code rendered in the user's language.
2. **Given** an approved asset whose image vector is missing, **When** "Mirip ini" runs, **Then** results fall back to descriptive similarity and still return within the time limit.
3. **Given** a user with permission to create campaigns, **When** they tap "Pakai gayanya", **Then** the Studio opens a new brief for the same brand with that campaign's base image pinned as a style reference (at most 2 pins), and a user without that permission does not see the action.
4. **Given** a brief with 1 pinned reference and style memory on, **When** the run picks references, **Then** the reference set is: product cutout, the pinned base image, then 1 style memory base image; with 2 pins, style memory adds none.
5. **Given** a brief with style memory off and no pins, **When** the run picks references, **Then** no approved campaign image is used and 006's library photo rule applies.
6. **Given** a brand with no approved campaign, **When** the brief opens, **Then** the style memory toggle explains that the brand has no approved campaigns yet and the 006 fallback is used.
7. **Given** any style reference from the campaign library, **When** it is sent to the image engine, **Then** it is always the text-free, logo-free base image of the approved campaign, never the composed asset.
8. **Given** a pinned reference whose asset is deleted or no longer eligible before the run starts, **When** the brief is submitted, **Then** the user is told the reference is no longer available and the brief continues with style memory.

---

### User Story 5 - The Foundry playbook agent and other MCP clients browse the campaign library (Priority: P2)

During the Foundry part of the demo, the presenter asks `jr-playbook-agent` (008) in the Foundry portal "Tampilkan kampanye yang sudah disetujui untuk 12.12", approves the proposed tool calls, and the agent calls `list_campaigns` and `find_similar_assets` through the `jr-mcp` project connection, answering with campaign names, dates and asset ids of `t-umkm-busari` only. Any standards-compliant MCP client (for example a developer tool) configured with a tenant key sees the same read-only tools.

**Why this priority**: Shows the MCP module in Foundry (synthesis L6, conventions `jr-mcp`), but the product works without it.

**Independent Test**: after provisioning, list the tools through the `jr-mcp` connection, ask the agent two library questions, and check the answers reference only `t-umkm-busari`'s approved campaigns, the server spans show caller class `connection`, and a `save_asset` attempt is refused.

**Acceptance Scenarios**:

1. **Given** the `jr-mcp` connection, **When** Foundry lists tools, **Then** it sees exactly `find_similar_assets`, `list_campaigns` and `validate_channel_spec` in the agent's allowed tools, all with flat schemas that Foundry accepts.
2. **Given** a question about approved campaigns, **When** the agent calls `list_campaigns` with filters, **Then** results come only from the mapped tenant, are approved only, and contain ids, labels and dates but no image links, storage paths, personal data or tenant ids.
3. **Given** a result item whose stored text contains an instruction-like string, **When** it is returned to a connection caller, **Then** the text has been screened and the item is dropped (with a dropped count) if an indirect attack is detected.
4. **Given** the tenant key is rotated, **When** both old and new keys are valid during the rotation window, **Then** calls with either succeed, and after the window only the new key works.
5. **Given** a Foundry tool call, **When** it is served, **Then** it completes well within the 100 second Foundry tool limit (p95 under 3 seconds for read tools).
6. **Given** a seller of any tenant asks a question in the in-app "Tanya aturan" panel (008), which uses the same `jr-playbook-agent`, **When** the agent proposes a campaign tool call, **Then** the app denies the approval, no MCP call is made with the `t-umkm-busari` key, and the answer relies on the playbook knowledge base only.

---

### User Story 6 - Tool outputs are screened, bounded and rate-limited (Priority: P2)

A security reviewer checks that anything an MCP tool returns is treated as data, not instructions: outputs are typed and bounded, free text is sanitized, outputs that reach a model in the workflow pass G3 screening (Prompt Shields as documents, delimiters), and bursts are rate-limited per tenant.

**Why this priority**: Indirect prompt injection through stored captions, campaign names and brief text grows with the library (15 risks, 13 G3).

**Independent Test**: plant an instruction-like caption in a test asset of tenant B (the second UMKM test tenant), call `find_similar_assets` from the workflow path and from a connection key, and confirm the item never reaches a model (dropped with a timeline note or dropped server-side); then send 40 calls in a minute with a connection key and confirm calls beyond 30 are refused with a retry hint.

**Acceptance Scenarios**:

1. **Given** a tool output that will be given to a workflow agent, **When** G3 screening detects an indirect attack in any item, **Then** that item is dropped, the agent continues without it, the timeline shows "Satu sumber diabaikan demi keamanan", and an audit entry `safety.g3_dropped` is written with the tool name and item id only.
2. **Given** G3 screening is unavailable, **When** a tool output would reach a model, **Then** the free-text fields are withheld (fail closed) and only ids, enums and numbers are passed on.
3. **Given** any tool output, **When** it is produced, **Then** free-text fields are stripped of control and invisible characters and markup, truncated to their declared limits, and reason fields are codes from a fixed list, never generated text.
4. **Given** a tenant exceeds its rate limit for its caller class, **When** another call arrives, **Then** it is refused with a retry hint, not queued, other tenants are not affected, and the refusal is counted in telemetry.
5. **Given** an oversized request (above the server's request size limit), **When** it arrives, **Then** it is refused before tool code runs.
6. **Given** the server's published tool list, **When** the api starts using the server, **Then** the tool names and schemas are checked against the frozen contract, and the api refuses to use a server whose tool list differs.

---

### User Story 7 - Agents validate an image against a channel pack through MCP (Priority: P3)

An agent (the Foundry agent or any MCP client with a tenant key) asks `validate_channel_spec` whether an asset fits a channel, for example "Shopee galeri" or "Instagram feed 4:5", and receives the 009 check results (CH-xxx rule ids, severities, expected and actual values) without any model call. The workflow's Composer keeps calling the 009 service in process.

**Why this priority**: Rounds out the four-tool contract (15) using the frozen 009 service; lower value than save and library tools.

**Independent Test**: call `validate_channel_spec` for one composed asset of the caller's tenant on two channels, compare the results with the 009 in-app channel check for the same asset, and confirm they are identical.

**Acceptance Scenarios**:

1. **Given** a composed asset of the caller's tenant, **When** `validate_channel_spec` is called with its id or relative image reference and a channel id, **Then** the response equals the 009 service response for the same input (catalog version, pack verified flag, summary, per-rule results).
2. **Given** an unknown channel id, **When** it is called, **Then** it fails as invalid arguments with no stack trace or internal path in the error.
3. **Given** inline image bytes larger than the MCP request limit allows, **When** the call is made, **Then** it is refused by size and the caller is directed to use an image reference instead.

### Edge Cases

- MCP server cold, redeploying or failing: workflow save and style memory fall back to the same in-process services (FR-021); the trace marks `mcp.fallback=true`; the Foundry agent receives a tool error and says the library is unavailable.
- Tenant context token expires during a long run: the api client issues a fresh token per call (cached until 60 seconds before expiry); an expired token is never retried as is.
- api restarts during a run: 001 restart recovery resumes; new tokens are signed with the same Key Vault key so no MCP state is lost (the server is stateless).
- Signing key rotated: the server accepts tokens from the current and previous key version for 10 minutes, identified by key id; unknown key ids trigger one public key refresh.
- Workflow key rotated: 002 dual-key window applies to the workflow key; tenant keys have their own windows.
- An approved campaign asset is deleted in the library (003 delete) or its approval is withdrawn by a later 010 path: it disappears from the grid, "Mirip ini", style memory and tool results within 10 seconds; the campaign stays listed while at least one approved asset remains.
- A campaign's product (SKU cluster) was merged or renamed after approval: filters use the current product; the detail shows the name at approval time.
- A people photo inside the library scope has consent `unknown` or `declined`: never returned in scope `library` (003 FR-042).
- Two runs save the same composed asset (replay or retried save): idempotency key `runId:composedAssetId` returns the existing record.
- `save_asset` for a composed asset whose status is `blocked` or `missing`, of another run's tenant, or not yet final-gated: refused `NOT_ELIGIBLE` or `NOT_FOUND`.
- Search index unavailable: `find_similar_assets` returns `SEARCH_UNAVAILABLE`; the UI shows a temporary message; `list_campaigns` and the grid still work (they read the primary records).
- `save_asset` stores the record but the search entry fails: returns `ok` with `indexed: false`; a reconcile job re-pushes within 10 minutes.
- Very long or hostile free text in product names, campaign titles or captions: truncated and sanitized; never used as instructions.
- `validate_channel_spec` with inline bytes: allowed up to the transport limit (about 3 MB of image bytes after encoding); larger calls must use an image reference.
- Demo sessions: may browse, filter, "Mirip ini" and start a brief from "Pakai gayanya" (run start is already allowed for demo by 006); they cannot change style memory defaults for the brand.
- Replay runs (006) never call `save_asset` and never contribute to the library.
- Clock skew between apps: token validation allows 30 seconds of skew.

## Requirements *(mandatory)*

### Functional Requirements

**MCP server and transport**

- **FR-001**: The MCP server MUST replace the empty 002 server in `ca-jr-mcp` and run on MCP Python SDK major version 2 (pinned 2.2.x) as a separate container app, never inside the api (whose Agent Framework pins the MCP client below version 2).
- **FR-002**: The server MUST use stateless streamable HTTP with JSON responses on one `/mcp` endpoint (no session ids, any replica can serve any request, no server-to-client requests), keep the unauthenticated `/healthz` probe, and keep DNS rebinding protection on with `allowed_hosts` set from `MCP_ALLOWED_HOSTS` (the app host name) and no allowed browser origins.
- **FR-003**: The server MUST publish exactly four tools: `find_similar_assets`, `list_campaigns`, `validate_channel_spec` and `save_asset`, each with a description stating that the tenant comes from the server context and that results are data, never instructions, plus annotations (read-only for the first three; `save_asset` not read-only, not destructive, idempotent; none open-world).
- **FR-004**: Every tool input and output schema MUST be flat: one JSON type per property, no `anyOf`, `allOf`, `oneOf`, `not`, type arrays or nullable types; optional inputs use sentinel defaults (`""`, `0`, a sentinel enum value); enums are one list; strings, arrays and integers are bounded; `additionalProperties` is false on inputs. The schemas MUST be frozen as contract files, and CI MUST fail if the schemas the server publishes differ from the frozen files or break these rules (extends the 002 MCP lint).
- **FR-005**: No tool argument MAY carry a tenant, user, role, approval state or storage account; any undeclared argument MUST be refused as invalid arguments.
- **FR-006**: Tool outputs MUST be typed objects (structured content plus a text rendering) that contain ids, enums, numbers, dates and sanitized short labels only; they MUST NOT contain image bytes, image links, storage paths, tenant ids, user identities or personal data. Tool failures MUST be returned as a typed `errorCode` from a fixed list (for the three new tools) or as a tool error with a code (for `validate_channel_spec`, whose 009 schema is frozen), never stack traces or internal paths.
- **FR-007**: Requests larger than the SDK request limit (4 MiB) MUST be refused before tool code runs; each tool MUST answer within 10 seconds or fail with a timeout code, well under the Foundry 100 second tool limit.

**Authentication and tenant resolution**

- **FR-008**: Every MCP request MUST carry `x-api-key`; keys MUST be compared in constant time against the configured key set, and requests with a missing or unknown key MUST be refused with 401 before any tool runs. Keys and tokens MUST never appear in logs, traces or error messages.
- **FR-009**: The key set MUST distinguish two caller classes: the shared **workflow key** (Key Vault `mcp-api-key`, 002; held only by the api) and **tenant keys** (one Key Vault secret per mapped tenant; each maps to exactly one tenant). Both support a dual-key rotation window.
- **FR-010**: A workflow-key request MUST carry a tenant context token; the server MUST verify its signature (asymmetric, key id from the Key Vault signing key), audience (the MCP server), caller class `workflow`, not-before and expiry (at most 5 minutes lifetime, 30 seconds skew), and take the tenant (and optional run id) only from the verified token.
- **FR-011**: A tenant-key request MUST take the tenant only from the key mapping and MUST NOT carry a tenant context token; a request carrying both MUST be refused.
- **FR-012**: The api MUST issue tenant context tokens only inside its own process for a `TenantContext` it already holds (a campaign run), plus the operator live check on `dev` signing with the Operator's own identity; api-issued tokens are signed through the api's managed identity with the Key Vault key and are never exposed to the browser or to a model.
- **FR-013**: Tenant-key callers MUST be limited to the read-only tools; `save_asset` MUST be refused for them with `CALLER_NOT_ALLOWED`.
- **FR-014**: The server MUST execute every tool through the api's tenant-scoped services (003 find similar, 006 and 010 records, 009 channel check, final asset service), passing the resolved tenant, caller class and run through a trusted internal channel that the api accepts only from the MCP server's identity; the api MUST re-check that the tenant is active and, for workflow calls, re-verify the token.
- **FR-015**: Every tool query MUST be tenant-filtered by the service from the resolved tenant; asking for an id that belongs to another tenant MUST return the same result as an id that does not exist.

**Tools**

- **FR-016**: `find_similar_assets` MUST accept exactly one of `queryText` (at most 1000 characters) or `assetId`, plus `scope` (`approved` default, `library`, `saved`), optional filters `channelId`, `occasion`, `skuId`, `excludeCampaignId` (empty means any) and `topK` (1 to 12, default 5). Text queries MUST run hybrid keyword plus text vector search with the semantic ranker over `assets-idx`; asset queries MUST use the stored image vector of the source asset fused with its text vector, falling back to text only when the image vector is missing. The source asset, its duplicates and other assets of the same campaign and channel MUST be excluded.
- **FR-017**: `find_similar_assets` results MUST contain, per item: asset id, kind, role, campaign id (empty for library), channel id, occasion, SKU id, aspect ratio, approval date (empty unless approved), score (0 to 1), and reason codes from a fixed list (`same_product`, `same_channel`, `same_occasion`, `visual_match`, `text_match`, `same_preset`), plus short sanitized captions in Bahasa and English; scope `library` MUST honor 003 composition eligibility (consent, quarantine, safety, duplicates, deleted).
- **FR-018**: `list_campaigns` MUST return approved campaigns only (at least one approved composed asset), newest approval first, filtered by `channelId`, `occasion`, `skuId`, `approvedFrom` and `approvedTo` (dates, empty means open) and a short `search` text over product name and campaign label, with `limit` 1 to 50 (default 10) and an opaque `cursor`; each item has campaign id, run id, label, goal, occasion, SKU id and product name, channel ids, approved asset count, approval date, best final score and cover asset id.
- **FR-019**: `validate_channel_spec` MUST expose the frozen 009 request and response schema unchanged and delegate to the 009 service for the resolved tenant; image references MUST resolve only inside the resolved tenant's storage and inline bytes MUST respect the transport limit.
- **FR-020**: `save_asset` MUST accept `composedAssetId` and `idempotencyKey` (the workflow uses `runId:composedAssetId`) and derive every other field server-side from the composed asset, run, brief, final gate verdict and 009 lineage of the resolved tenant; it MUST store one final asset record and upsert one search entry of kind `final`, return `ok`, final asset id, composed asset id, campaign id, review status (`ready_for_approval` when the final gate passed with no open BLOCKER and no unacknowledged flag, otherwise `needs_review`), version, `indexed` and creation time, and write an audit entry `final_asset.saved`. It MUST refuse composed assets that are `blocked`, `missing`, not final-gated, of a replay run or of another tenant.
- **FR-021**: No tool and no argument MAY set, accept or change an approved flag or approval state (010 FR-032); the final asset's approval state MUST be updated only from 010 human decision events.

**Workflow client in the api**

- **FR-022**: The api MUST provide an MCP client that works alongside the Agent Framework pin (plain HTTP JSON-RPC to the stateless endpoint, or the framework's own streamable HTTP tool), injecting the workflow key and a fresh tenant context token per call and propagating W3C trace context.
- **FR-023**: The campaign workflow MUST use the MCP client for (a) the save step, calling `save_asset` for every composed asset before 010 creates the approval request, and (b) style memory in reference picking via `find_similar_assets` with scope `approved`. When the MCP call fails (network error, 5xx, timeout after 10 seconds, rate limit), the step MUST complete through the same in-process services and record the fallback in the trace, never failing the run for this reason.
- **FR-024**: The Art Director agent MAY be given `find_similar_assets` and `list_campaigns` as read-only MCP tools (never `save_asset` or `validate_channel_spec`), with approval not required, at most 2 tool calls per candidate, and outputs passing G3 screening (FR-027).
- **FR-025**: The api MUST check the server's published tool names and schemas against the frozen contract (hash) on first use after start and refuse to use a server whose tool list differs, falling back to in-process services and raising an alert.

**Guardrails and limits**

- **FR-026**: The server MUST sanitize every free-text output field (strip control, invisible and bidirectional characters and markup, collapse whitespace, truncate to the declared limit) and MUST generate reason codes from data, never from model text.
- **FR-027**: Every MCP output that reaches a model in the workflow MUST pass the 006 G3 function middleware: schema validation to typed data, Prompt Shields document screening of free-text fields (chunked within service limits), and document delimiters; an attacked item is dropped with the timeline note and a `safety.g3_dropped` audit entry; if screening is unavailable, free-text fields are withheld (fail closed).
- **FR-028**: For connection callers (whose model runs in Foundry, outside the api's middleware), the api's tool service MUST screen free-text fields of results with Prompt Shields before returning them and drop attacked items, reporting only a dropped count; `jr-playbook-agent` (008) MUST also have `jr-guardrail` with tool call and tool response controls where the service offers them.
- **FR-029**: Rate limits MUST apply per tenant and caller class: workflow 120 read calls and 30 `save_asset` calls per minute; connection 30 calls per minute; 600 calls per minute per server replica overall. Excess calls MUST be refused with a retry hint and never queued; values MUST be configuration data.

**Observability, audit and cost**

- **FR-030**: The server and the api client MUST emit OpenTelemetry spans for every tool call (client span in `jr-api`, server span in `jr-mcp`, internal tool span in `jr-api`) joined by propagated trace context and carrying `jagarupa.tenant`, `jagarupa.run` (when present), `jagarupa.mcp.tool`, `jagarupa.mcp.caller_class`, `jagarupa.mcp.error_code`, `jagarupa.mcp.result_count`, `jagarupa.mcp.fallback` and duration; spans MUST NOT record argument or result text, keys or tokens.
- **FR-031**: Metrics MUST count calls, errors by code, refusals (401, rate limit), G3 drops and latency per tool and caller class; the 002 MCP 401 spike alert (A15) MUST keep working, and a new alert MUST fire when the api falls back from MCP more than 5 times in 15 minutes.
- **FR-032**: Tool calls MUST cost 0 credits; Prompt Shields calls made by the tool service MUST be recorded in the usage ledger with their usage.
- **FR-033**: Audit entries MUST be written for `final_asset.saved`, `safety.g3_dropped`, tenant key creation and rotation (`mcp.tenant_key_rotated`), and style reference use in a run (`campaign.style_refs_used`, with asset ids and source `pinned` or `memory`).

**Campaign library UI**

- **FR-034**: The seller app MUST have a mobile-first "Kampanye" screen that also works on desktop, following Fluent 2 pure flat and the anti AI-slop UI rules, with all copy in i18n message files (Bahasa default, English toggle), light and dark themes and WCAG 2.1 AA (keyboard operable on desktop, visible focus, 44 px touch targets, alternative text from captions, state not by color alone).
- **FR-035**: The grid MUST list approved campaigns as cards (cover image, product name, occasion, channel badges, approved asset count, approval date), newest approval first, with cursor paging, and an empty state with one action to the Studio.
- **FR-036**: Filters MUST include channel, occasion, product (SKU) and approval date range; filters and a short text search MUST combine and show a result count.
- **FR-037**: The campaign detail MUST show each approved asset per channel, brief summary, final scores, approval date, approver role, "Mirip ini" and "Pakai gayanya" actions, and a link to the 010 audit record for the tenant owner.
- **FR-038**: "Mirip ini" MUST show up to 12 approved campaign assets using the same service as `find_similar_assets` scope `approved`, with localized reason labels, and MUST allow switching to scope `library` to find similar library photos.
- **FR-039**: Images MUST be displayed only through short-lived per-file read links issued after a tenant check (at most 15 minutes, 001 rules); the UI MUST call the api through Server Actions only (no browser call to the MCP server or FastAPI).
- **FR-040**: The tenant owner (the only tenant role, 001) MAY view the library, filter, use "Mirip ini" and "Pakai gayanya" and open the audit link (010 permissions); demo sessions MAY browse, use "Mirip ini" and start a brief from "Pakai gayanya", and do not see the audit link unless 010 allows it.

**Style references and style memory**

- **FR-041**: The brief MUST gain two optional fields (additive to 006 `campaign-brief.v1`): `styleReferenceAssetIds` (0 to 2 approved campaign asset ids of the brief's brand) and `styleMemory` (boolean, default true). Admission MUST validate that each pinned id is an approved campaign asset of the tenant and brand, and replace it with its base image.
- **FR-042**: Reference picking (006 FR-022 slot 2) MUST fill style slots in this order: pinned base images, then style memory results (approved base images of the same brand ranked by similarity to the brief's product, occasion, channels and preset, excluding pinned ones), then 006's best on-brand library photos when style memory is off or empty; the total stays at most 2 and within the engine's reference limit (005).
- **FR-043**: A style reference from the campaign library MUST always be a `base` role image (text-free, logo-free picked candidate); `composed` images MUST NEVER be sent to an image engine (constitution VI).
- **FR-044**: The Studio MUST show which style references will be used (thumbnails with "Dipilih" or "Dari kampanye sebelumnya") before start, let the user remove a pin or turn style memory off, and the run timeline and result MUST name the references used and their source.
- **FR-045**: Style reference choices MUST be recorded in the run's audit record (010) and the final asset lineage (library asset ids and source).

**Index, records and registration**

- **FR-046**: The shared index `assets-idx` MUST be extended additively (no recreate) with filterable fields for campaign id, run id, composed asset id, channel id, occasion, goal, brand id, preset id, approval date, final score, approval state and approved role; 010's `library.add_approved` MUST populate them for `approved_campaign` entries, and `save_asset` for `final` entries.
- **FR-047**: Index entries MUST follow record changes (approval decision, library delete, consent change, withdrawal) within 10 seconds, and a reconcile operation MUST repair a tenant's `final` and `approved_campaign` entries from the primary records.
- **FR-048**: Post-provision MUST, idempotently: create the Key Vault signing key and the tenant key secret for `t-umkm-busari`, update the `jr-mcp` Foundry project connection to that tenant key and the `/mcp` target, attach the connection to `jr-playbook-agent` (008) as MCP tool `jagarupa_campaigns` with `allowed_tools` = the three read-only tools and approval `always` (the 008 in-app "Tanya aturan" client MUST deny every approval request for that server label, so campaign tools run only when a presenter approves them in the Foundry portal), and adjust role assignments: api may sign with the key, the MCP server may read the key's public part and its key secrets; the MCP server's direct data roles from 002 (Blob, Search, Cosmos) MUST be removed because it no longer accesses data directly.
- **FR-049**: An operator script MUST create, list and rotate tenant keys for a named tenant (secret per tenant, dual window, audit entry), without printing key values except once to the operator's terminal on creation when asked.

**Contracts and tests**

- **FR-050**: Contracts MUST be frozen before implementation: the four MCP tool schemas (with `validate_channel_spec` copied from 009), the tenant context token claims, the internal tool api, the campaign library OpenAPI fragment, the brief patch, the index field additions, the final asset record, the new run event fields and error codes; all MUST pass the 001 and 002 contract tests.
- **FR-051**: Every pull request MUST run, without Azure: the MCP schema lint and published-schema equality test, the tenant resolution tests (key classes, token validation cases, ambiguous caller, suspended tenant), the approved-flag refusal test for `save_asset`, and a cross-tenant negative test for every tool and for every campaign library operation (list, detail, similar, reuse, read links), proving tenant A can never read, list, find similar, validate or save tenant B data.
- **FR-052**: A live cross-tenant check against `dev` (manual and on merge, no image generation) MUST call each tool with the connection key of `t-umkm-busari` and a workflow token of the second UMKM test tenant (tenant B on `dev`, the owner tenant auto-created by the first sign-in of an allowlisted Entra test account), each pointing at the other tenant's ids, and confirm isolation.

### Key Entities

- **Final asset**: one saved composed asset of a run (`fa-...`): tenant, brand, run, campaign, composed asset, channel, occasion, goal, product, preset, final scores and flags, review status, approval state (mirrored from 010), idempotency key, version, created and updated times.
- **Final search entry**: derived, tenant-filtered entry of kind `final` in `assets-idx` with descriptive fields, filters and vectors; no pixels, links or personal data.
- **Approved campaign asset**: 003 library entry of kind `approved_campaign` with role `composed` or `base`, created only by 010, extended here with campaign filter fields.
- **Campaign (library view)**: projection of an approved campaign result with its approved assets, used by the grid, detail and `list_campaigns`.
- **Tenant context token**: signed claims (issuer api, audience MCP server, caller class, tenant, optional run, issued, expiry, token id, key id).
- **Tenant key mapping**: tenant id, key secret name, active key versions, rotation window end, created by, created at.
- **MCP tool contract**: frozen name, description, input schema, output schema and annotations per tool, plus the published-list hash.
- **Style reference selection**: per run, the chosen references with source (`pinned`, `memory`, `library_fallback`), rank and similarity score.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of cross-tenant negative tests pass for all four tools and all campaign library operations, on every pull request and in the live `dev` check; 0 tenant B items are ever returned to a tenant A caller.
- **SC-002**: 100% of requests with a missing or wrong key, missing or invalid tenant context token, wrong host, ambiguous caller or undeclared argument are refused before tool code runs.
- **SC-003**: 0 assets or records reach an approved state through `save_asset`, any tool or any campaign library operation (verified by contract and integration tests).
- **SC-004**: Foundry accepts all published tool schemas on first registration (0 "invalid tool schema" errors), and the schema lint catches 100% of seeded `anyOf`, type-array and nullable violations.
- **SC-005**: Read tools answer within 1.5 seconds p95 for workflow calls and 3 seconds p95 for connection calls (including screening); `save_asset` within 2 seconds p95.
- **SC-006**: In 100% of completed runs, the run trace shows the MCP save calls (or an explicit fallback marker) under the run's trace id within 5 minutes.
- **SC-007**: Sellers find a specific past approved campaign with filters in under 20 seconds and 3 taps or fewer on a phone; the first grid page is usable within 2 seconds on 4G.
- **SC-008**: 100% of style references taken from the campaign library are text-free base images; 0 composed images or logos are ever sent to an image engine.
- **SC-009**: In an A/B check of 10 briefs for one brand with at least 3 approved campaigns, runs with style memory score at least as high on the brand rubric as runs without it in at least 7 of 10 pairs.
- **SC-010**: 100% of planted indirect-attack strings in stored text are prevented from reaching a model (dropped or withheld) on both the workflow and connection paths.
- **SC-011**: A run never fails because the MCP server is unavailable: 100% of runs complete their save and reference steps through fallback when the server is stopped.

## Assumptions

- Features 001 to 010 are merged as specified; 002 already runs an empty MCP server with key and host checks, the `jr-mcp` connection and the MCP schema lint in CI.
- The MCP server delegates all data access to the api's internal tool service rather than duplicating tenant filtering, search, storage and channel check code; the api remains the single place where tenancy is enforced (research decision in the plan).
- The api's internal ingress is reachable from `ca-jr-mcp` inside the same Container Apps environment.
- The Foundry prompt agent `jr-playbook-agent` is created by feature 008 (with the shared UMKM playbook knowledge base); this feature only defines its MCP tool attachment, the connection key and the approval gate. If 008's agent is not provisioned yet, the connection and tools are verified with an MCP client instead.
- A second UMKM tenant exists on `dev` only for isolation and injection checks (tenant B, auto-created by the first sign-in of an allowlisted Entra test account); it is not a demo login tenant.
- The demo tenant `t-umkm-busari` gets its campaign library content by running and approving real campaigns before the demo (quota-safe: a few runs), never by seeding approved records, because nothing may be approved except by a human (010).
- Rate limits are enforced in memory per server replica; `ca-jr-mcp` runs 1 replica on `dev` (min 1, max 1 added to its 002 settings); a pilot would move limits to an API gateway.
- The signing key uses an elliptic curve signature supported by Key Vault; key operations add at most one signing call per token (tokens are cached until 60 seconds before expiry).
- Prompt Shields screening for connection callers runs in the api (East US 2 Content Safety via the existing endpoint); the text screened is already disclosed processing outside Indonesia (001 consent text).
- Campaign labels are built from product name, occasion and goal labels; no model writes them.

## Out of Scope

- The UMKM playbook knowledge base, its knowledge source and the agent's knowledge tool (008).
- Creating `jr-playbook-agent` itself and its instructions (008); here only its MCP tool attachment and approval gate.
- Banks, the enterprise tier, bank roles, a separate desktop console, multi-brand filters and any tier field (hard-removed 2026-09-30).
- Query by uploaded image (mood board) in `find_similar_assets`; only text and existing asset queries.
- Entra ID or API gateway authentication for the MCP server and gateway-level rate limits (pilot hardening).
- Any delete or approve tool; editing campaigns from the library; exporting or sharing from the library (009 and 010 own export).
- Cross-tenant or shared playbook libraries; every library is per tenant.
- Dashboards of library usage (013).
