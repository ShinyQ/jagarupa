# JagaRupa MCP server (`ca-jr-mcp`)

MCP server `jagarupa` (feature 011): stateless streamable HTTP at `/mcp` (MCP Python SDK v2,
low-level `Server` inside Starlette, JSON responses), `GET /healthz` open. Four tools, published
exactly as frozen in `contracts/mcp/*.json` (hash in `contracts/mcp/tools.sha256`):
`find_similar_assets`, `list_campaigns`, `validate_channel_spec` (read) and `save_asset` (workflow
only). The server holds no data access: it resolves the caller and forwards every call to the api
internal tool service `POST {INTERNAL_API_URL}/internal/v1/tools/{tool}` with an Entra token of
`id-jr-mcp` for `API_AUDIENCE` and headers `X-JR-Tool-Tenant`, `X-JR-Tool-Caller-Class`,
`X-JR-Run-Id`, `X-JR-Tenant-Context` (workflow), `X-Request-Id`, `traceparent`.

Request order (research R5, `app/gateway.py` then `app/tools/`):

1. Body size limit 4 MiB (413).
2. Host / Origin check with the SDK transport security (`MCP_ALLOWED_HOSTS` plus localhost; no
   browser origin is allowed): 421 / 403.
3. `x-api-key` (constant time over SHA-256) and caller class (401 `UNAUTHENTICATED`):
   - workflow key (`MCP_API_KEYS`, `new,old` during rotation) must carry an ES256 tenant context
     token in `X-JR-Tenant-Context` (signer `MCP_SIGNER_KEY_ID`, current and previous key version,
     30 s skew, `aud jr-mcp`, `iss jr-api`, `cls workflow`, lifetime at most 300 s);
   - tenant key (Key Vault secret `mcp-key-<tenantId>` for tenants in `MCP_TENANT_KEY_SECRETS`,
     refreshed every 5 minutes) must not carry a token (ambiguous caller).
4. Rate limit per `(tenant, class, bucket)` plus a replica bucket (`config/limits.yaml`): 429 with
   `Retry-After`, never queued.
5. Tool allow-list per class (`config/tools.yaml`; connection callers get `CALLER_NOT_ALLOWED` for
   `save_asset` and only see the three read tools in `tools/list`).
6. Arguments validated against the frozen input schema (undeclared arguments, such as a tenant id,
   are `BAD_ARGS`), defaults applied, semantic checks.
7. api call with a 10 s timeout (`TIMEOUT`), api errors mapped to `errorCode`, output free text
   sanitized (`app/sanitize.py`) and validated against the frozen output schema (`INTERNAL` on
   violation). `validate_channel_spec` returns the 009 output unchanged or `isError` with text
   `{"errorCode": "<code>"}`.

Telemetry: span `mcp.server {tool}` (context from `traceparent`), metrics `jr.mcp.calls`,
`jr.mcp.errors`, `jr.mcp.refusals`, `jr.mcp.latency`; exported only when
`APPLICATIONINSIGHTS_CONNECTION_STRING` is set. No argument or result text, keys or tokens.

The image is built from the repo root (`azure.yaml` context `../..`,
`Dockerfile.dockerignore`) so `contracts/mcp/` ships at `/app/contracts/mcp`
(`MCP_CONTRACTS_DIR`; locally the repo `contracts/mcp` is used).

```bash
cd services/mcp
uv sync
MCP_API_KEYS=dev-key uv run uvicorn app.main:app --reload --port 8100
uv run ruff check . && uv run ruff format --check . && uv run pytest -q
uv run python -m scripts.export_tools --hash-only    # must equal contracts/mcp/tools.sha256
uv run python -m scripts.export_tools --write-hash   # after a deliberate contract change
```
