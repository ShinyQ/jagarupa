# postprovision.d: extension steps for later features

The post-provision hook (`infra/hooks/jrhooks/postprovision.py`) runs the core steps, then every
module in this folder whose file name matches `NN-<name>.py`, in lexical order, then the summary.

Contract for an extension module:

- Expose `run(ctx) -> dict`. `ctx.get(KEY)` reads azd env values and provisioning outputs;
  `ctx.role_assignments_deployed` tells whether ARM role assignments exist.
- Return a dict valid against `infra/contracts/postprovision-step.schema.json`
  (`step` like `50_playbooks`, `owner` like `008-playbook`, `status` pass, warn, fail or skip,
  `summary`, `durationMs`). `jrhooks.postprovision.result()` builds one.
- Be idempotent (PUT with the full definition, or compare then write) and never print secrets.
- Use `jrhooks.azure.request()` / `arm()` for REST calls with retry.

First consumer: feature 008 adds the playbook upload and the `jr-playbook-agent` prompt agent on
top of `kb-umkm-playbook` and `jr-kb-playbook-mcp`.

## Steps in this folder

| File | Owner | What it does |
|---|---|---|
| `31-library-index.py` | 003 | Adds the Smart Asset Library fields to `assets-idx` (keeps content fields other features add to `sem`) |
| `33-campaign-index.py` | 011 | Adds the campaign library fields and `campaignLabel` in `sem` to `assets-idx` (GET, merge, PUT; never recreate). `--write-data` refreshes `infra/data/search/assets-idx.json` |
| `34-mcp-tenant-keys.py` | 011 | Creates Key Vault secret `mcp-key-<tenantId>` for each tenant in `MCP_TENANT_KEY_SECRETS` when absent (value never printed); sets `JR_MCP_TENANT_KEYS_READY=true` so the next provision grants row M9 |
| `35-foundry-jr-mcp.py` | 011 | Owns connection `jr-mcp` (target `<mcp>/mcp`, `x-api-key` = current key of `mcp-key-t-umkm-busari`) and attaches MCP tool `jagarupa_campaigns` (three read tools, approval `always`) to `jr-playbook-agent` when 008 created it |
| `60-seed-library.py`, `61-seed-brand.py` | 003, 004 | Demo seed |
| `63-seed-password-users.py` | 001 (FR-005a) | Upserts the seeded email + password accounts `seller@jagarupa.dev` (owner of `t-umkm-busari`) and `ops@jagarupa.dev` (operator) with argon2id hashes; passwords reused from or written to Key Vault `seed-password-seller` / `seed-password-ops`, never printed. Skipped unless password login is on (`JR_PASSWORD_LOGIN_ENABLED=true`, or unset and env `dev`) |
| `70-ops-workbook-url.py` | 013 | Checks `wb-jr-{env}` (`AZURE_WORKBOOK_ID` output) with an ARM GET and writes the portal link to the azd env as `OPS_WORKBOOK_URL` when it changed; `ca-jr-web` takes it on the next provision (Bicep derives the same link until then) |
