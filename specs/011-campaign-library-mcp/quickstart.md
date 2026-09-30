# Quickstart: Campaign Library and MCP Server (011)

Validation guide. Details live in [contracts/](contracts/README.md) and [data-model.md](data-model.md).

## Prerequisites

- Features 001 to 010 merged; `azd` environment `dev` provisioned by 002; signed in with the Operator role (002).
- `uv`, `bun`, `azd`, `az` installed; `azd env get-values` resolves `SERVICE_MCP_URI` and the Key Vault name.
- For the live checks: at least 3 campaigns approved by a human in the demo tenant `t-umkm-busari` and 1 in tenant B (the second UMKM test tenant, auto-created by the first sign-in of an allowlisted Entra test account), made with real runs (no seeded approvals).

## 1. Contract and PR tests (no Azure)

```bash
cd services/mcp && uv run pytest tests/contract tests/auth tests/tenancy tests/limits tests/sanitize
cd services/api && uv run pytest tests/contract tests/campaign_library tests/mcp_client tests/tenancy -k "campaign_library or mcp or tool"
bun run typecheck && bun run lint && bun run test:i18n
```

Expected: published tool schemas equal `contracts/mcp/*.json`; lint finds no combinators, type arrays or nullables; `tools.sha256` matches; every tenant resolution case refused or accepted as in the matrix (research R5); every cross-tenant case returns not found or empty; `save_asset` never yields `approved`.

## 2. Deploy

```bash
azd deploy mcp && azd deploy api && azd deploy web
azd hooks run postprovision   # 33_campaign_index, 34_mcp_tenant_keys, 35_foundry_jr_mcp (idempotent)
```

Expected: `/healthz` 200 without key; `POST /mcp` without key 401; with a wrong Host 421; the index shows the new fields; Key Vault has `mcp-tenant-context-signer` and `mcp-key-t-umkm-busari`; `id-jr-mcp` has no Blob, Search or Cosmos data roles.

## 3. Workflow path and trace (US1)

1. In the seller app as `t-umkm-busari`, start one campaign run with style memory on (1 image run, quota-safe).
2. When it finishes, open the run timeline: a `campaign.style_refs_selected` event lists base asset ids with source `memory` (or `library_fallback` when the tenant has no approved campaigns).
3. In Application Insights, query the run's trace: spans `mcp.client find_similar_assets`, `mcp.server find_similar_assets`, `tools.find_similar_assets`, and one `save_asset` triple per composed asset, all under one operation id, with `jagarupa.mcp.caller_class=workflow`.
4. In Cosmos `jr/assets`, one `final_asset` per composed asset with `reviewStatus` and `approvalState=pending_approval`; no `approved` field.
5. Stop `ca-jr-mcp` (scale to 0 temporarily), run the save step again through a retry of the same run's save hook with `scripts/replay_save.py <runId>`: the step completes with `savedVia=in_process` and `jagarupa.mcp.fallback=true`. Restore the app.

## 4. Campaign library UI (US3, US4)

1. Seller: open "Pustaka" then the "Kampanye" tab; filter by channel, occasion, product and date; open a campaign; tap "Mirip ini"; tap "Pakai gayanya" and confirm the Studio brief shows the pinned base image and one "Dari kampanye sebelumnya" image.
2. Same on a desktop browser as the tenant owner; open the audit link from the campaign detail.
3. Turn style memory off in a brief and check the preview shows none.

## 5. Foundry connection (US5)

1. In the Foundry portal (`proj-jr-dev`), open connection `jr-mcp`: target `https://ca-jr-mcp.<domain>/mcp`, custom key `x-api-key` from `mcp-key-t-umkm-busari`; `jr-playbook-agent` (008) has MCP tool `jagarupa_campaigns` with the three read tools and approval `always`.
2. If `jr-playbook-agent` exists (008), ask "Kampanye apa saja yang sudah disetujui untuk 12.12?" and approve the proposed calls in the portal; else use any MCP client: `npx @modelcontextprotocol/inspector` with the tenant key, list tools (3 visible to the agent), call `list_campaigns`.
3. Call `save_asset` with the tenant key: `CALLER_NOT_ALLOWED`.
4. In the seller app (any tenant), ask a question in "Tanya aturan" (008) that tempts a campaign lookup: the approval is denied, no `mcp.server` span with caller class `connection` appears for that request.

## 6. Live cross-tenant check (US2, manual and on merge)

```bash
cd services/api && uv run python -m scripts.mcp_live_check --env dev
```

Expected: for each tool, `t-umkm-busari` (tenant key) and tenant B (workflow token) never see the other's ids; malformed tokens, wrong keys, ambiguous callers and tenant-like arguments refused; 0 image generations.

## 7. Guardrails (US6)

1. `uv run python -m scripts.mcp_live_check --plant-injection` writes an instruction-like caption into a tenant B asset (tenant B has its own `dev`-only tenant key created with `infra/scripts/mcp-tenant-key.sh create <tenantB>`, never placed in a Foundry connection), then calls `find_similar_assets` as connection (item dropped, `droppedForSafety=1`) and runs the Art Director helper path (timeline "Satu sumber diabaikan demi keamanan", audit `safety.g3_dropped`). The script removes the planted asset afterwards.
2. Burst 40 calls in a minute with the tenant key: calls beyond 30 get 429 with `Retry-After`.

## 8. E2E (merge to `main` and manual dispatch)

The existing happy-path run asserts the trace contains `mcp.server save_asset` and the campaign appears in "Kampanye" after the scripted approval step of 010.
