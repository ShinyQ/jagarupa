# JagaRupa MCP server (`ca-jr-mcp`)

Minimal MCP server from feature 002 (research R14): stateless streamable HTTP at `/mcp`
(`mcp` SDK `MCPServer` inside Starlette), no tools registered yet, so `tools/list` is empty.

- Every path except `GET /healthz` requires header `x-api-key` matching one of `MCP_API_KEYS`
  (comma list, so a rotation window can hold `new,old`). With `MCP_REQUIRE_API_KEY=true` and no
  keys configured, everything but `/healthz` answers 401.
- `MCP_ALLOWED_HOSTS` (comma list) feeds the transport DNS rebinding protection; localhost is
  always allowed for local development.
- Telemetry goes to Application Insights only when `APPLICATIONINSIGHTS_CONNECTION_STRING` is set
  (`OTEL_SERVICE_NAME` defaults to `jr-mcp`).

```bash
cd services/mcp
uv sync
MCP_API_KEYS=dev-key uv run uvicorn app.main:app --reload --port 8100
uv run ruff check . && uv run pytest -q
```

Tools added by later features must keep flat input schemas (no `anyOf`, `oneOf`, `allOf`);
`tests/test_tools_contract.py` and `scripts/lint-mcp-schemas.mjs` check this.
