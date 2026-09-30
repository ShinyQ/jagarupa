# Contracts: Campaign Library and MCP Server (011)

Frozen before implementation (constitution XIII). Every schema is flat: no `anyOf`, `allOf`, `oneOf`, `not`, type arrays or nullable types.

| File | Purpose | Consumed by |
|---|---|---|
| `mcp/find_similar_assets.json` | MCP tool: name, description, annotations, input and output schemas | `services/mcp`, api client, Foundry `jr-playbook-agent` (008), lint |
| `mcp/list_campaigns.json` | MCP tool | same |
| `mcp/save_asset.json` | MCP tool (workflow only) | `services/mcp`, api save step |
| `mcp/validate_channel_spec.json` | MCP tool, byte copy of 009 `contracts/mcp/validate_channel_spec.json` | `services/mcp`, 009 service |
| `tenant-context-token.v1.schema.json` | decoded header and claims of the workflow tenant context token | api issuer, MCP verifier, api re-verifier |
| `internal-tools.openapi.yaml` | internal api routes the MCP server calls (tenancy enforced in api) | `services/mcp`, `services/api` |
| `openapi.campaign-library.yaml` | public api fragment for the campaign library UI (Server Actions) | web, snapshot |
| `final-asset.v1.schema.json` | `final_asset` record | api `FinalAssetService` |
| `campaign-brief.v1.patch.json` | adds `styleReferenceAssetIds`, `styleMemory` to 006 brief | Studio, admission |
| `run-event.campaign-library.patch.json` | adds `campaign.style_refs_selected` and step phases | engine, timeline |
| `assets-idx.campaign-fields.json` | additive index fields and `approved_campaign` kind | post-provision, query builder, 010 `add_approved` |
| `error-codes.md` | api, transport and tool error codes | all |
| `examples/` | valid instances used by contract tests | tests |

Placement in the repo (task T001 to T006): `contracts/mcp/*.json` (the 002 lint already scans this folder), `contracts/mcp/tools.sha256` (hash of the normalized four-tool list), `contracts/campaign-library/*`, merged patches into `contracts/campaign/campaign-brief.v1.schema.json` and `contracts/events/run-event.v1.schema.json`, public fragment merged into `contracts/openapi/api.snapshot.json`, internal fragment kept as `contracts/openapi/internal-tools.snapshot.json`.

Rules that tests enforce:

- The schemas the running server publishes (`tools/list`) equal these files after normalization.
- No tool input declares a tenant, user, role, approval or storage field; `additionalProperties: false` on inputs.
- `save_asset` output `reviewStatus` never contains `approved`; no schema in this folder has an `approved` property.
- Tool outputs contain no URL, path or tenant field (string properties named `*Url`, `*Path`, `tenant*` are rejected by the lint for `contracts/mcp/`).
