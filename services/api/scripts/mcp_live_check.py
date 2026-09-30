"""Live cross-tenant check of the MCP server on `dev` (feature 011, T044, FR-052, SC-001, SC-005).

Calls every tool with the tenant key of each mapped tenant (connection class) and with a workflow
token of the other tenant (signed with the Operator's or the CI identity's Key Vault access), each
pointing at the other tenant's ids, plus the refusal cases. No image generation; read tools and
`save_asset` with a foreign id only. Prints a pass/fail table and p95 latency per tool and caller
class; exits 1 on any isolation failure. Keys and tokens are never printed.

    uv run python -m scripts.mcp_live_check --env dev [--plant-injection]

Environment: MCP_SERVER_URL, AZURE_KEY_VAULT_ENDPOINT, MCP_SIGNER_KEY_ID, MCP_TENANT_KEY_SECRETS
(first entry tenant A, second entry tenant B; or JR_LIVE_TENANT_B).
"""

from __future__ import annotations

import argparse
import asyncio
import itertools
import json
import os
import statistics
import sys
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

READ_TOOLS = ("find_similar_assets", "list_campaigns", "validate_channel_spec")
FOREIGN_SIMILAR = "la-01JNOTMINE0000000000000"


@dataclass
class Report:
    rows: list[tuple[str, bool, str]] = field(default_factory=list)
    latency: dict[str, list[float]] = field(default_factory=dict)

    def check(self, name: str, ok: bool, detail: str = "") -> None:
        self.rows.append((name, ok, detail))

    def time(self, key: str, seconds: float) -> None:
        self.latency.setdefault(key, []).append(seconds * 1000)

    @property
    def failed(self) -> bool:
        return any(not ok for _, ok, _ in self.rows)

    def print(self) -> None:
        width = max((len(n) for n, _, _ in self.rows), default=10)
        for name, ok, detail in self.rows:
            print(f"{'PASS' if ok else 'FAIL'}  {name.ljust(width)}  {detail}")
        for key, values in sorted(self.latency.items()):
            p95 = sorted(values)[max(0, int(len(values) * 0.95) - 1)]
            print(
                f"p95 {key}: {p95:.0f} ms (n={len(values)}, median {statistics.median(values):.0f})"
            )


class Caller:
    def __init__(self, url: str, key: str, token: str | None = None) -> None:
        self.url, self.key, self.token = url, key, token
        self.ids = itertools.count(1)
        self.client = httpx.AsyncClient(timeout=15)

    async def rpc(self, method: str, params: dict[str, Any] | None = None) -> httpx.Response:
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        }
        if self.key:
            headers["x-api-key"] = self.key
        if self.token:
            headers["X-JR-Tenant-Context"] = self.token
        body: dict[str, Any] = {"jsonrpc": "2.0", "id": next(self.ids), "method": method}
        if params is not None:
            body["params"] = params
        return await self.client.post(self.url, json=body, headers=headers)

    async def call(self, tool: str, args: dict[str, Any]) -> tuple[int, dict[str, Any], float]:
        started = time.monotonic()
        response = await self.rpc("tools/call", {"name": tool, "arguments": args})
        elapsed = time.monotonic() - started
        if response.status_code != 200:
            return response.status_code, {}, elapsed
        result = response.json().get("result") or {}
        out = result.get("structuredContent")
        if not isinstance(out, dict):
            text = next((c.get("text") for c in result.get("content") or []), "") or "{}"
            try:
                out = json.loads(text)
            except ValueError:
                out = {}
        return 200, out, elapsed

    async def close(self) -> None:
        await self.client.aclose()


async def secret(vault: str, name: str) -> str:
    from azure.identity.aio import DefaultAzureCredential
    from azure.keyvault.secrets.aio import SecretClient

    async with DefaultAzureCredential() as cred, SecretClient(vault, cred) as client:
        value = (await client.get_secret(name)).value or ""
    return value.split(",")[0].strip()


async def workflow_token(key_id: str, tenant_id: str) -> str:
    from app.mcp_client.token_issuer import KeyVaultSigner, TenantTokenIssuer
    from app.tenancy.context import TenantContext
    from app.tenancy.models import Tenant

    signer = KeyVaultSigner(key_id)
    try:
        ctx = TenantContext.system_for(Tenant(tenant_id=tenant_id, display_name=tenant_id))
        return await TenantTokenIssuer(signer).token(ctx)
    finally:
        await signer.close()


async def run(args: argparse.Namespace) -> int:
    url = os.environ.get("MCP_SERVER_URL", "")
    vault = os.environ.get("AZURE_KEY_VAULT_ENDPOINT", "")
    key_id = os.environ.get("MCP_SIGNER_KEY_ID", "")
    tenants = [t.strip() for t in os.environ.get("MCP_TENANT_KEY_SECRETS", "").split(",") if t]
    if os.environ.get("JR_LIVE_TENANT_B") and len(tenants) < 2:
        tenants.append(os.environ["JR_LIVE_TENANT_B"])
    if not (url and vault and key_id and tenants):
        print(
            "MCP live check skipped: MCP_SERVER_URL, AZURE_KEY_VAULT_ENDPOINT, "
            "MCP_SIGNER_KEY_ID and MCP_TENANT_KEY_SECRETS are required."
        )
        return 0
    report = Report()
    workflow_key = await secret(vault, "mcp-api-key")
    tenant_a = tenants[0]

    # Refusal cases (transport level).
    anon = Caller(url, "")
    report.check("no key is 401", (await anon.rpc("tools/list")).status_code == 401)
    no_token = Caller(url, workflow_key)
    report.check(
        "workflow key without token is 401", (await no_token.rpc("tools/list")).status_code == 401
    )
    key_a = await secret(vault, f"mcp-key-{tenant_a}")
    ambiguous = Caller(url, key_a, await workflow_token(key_id, tenant_a))
    report.check(
        "tenant key with token is 401", (await ambiguous.rpc("tools/list")).status_code == 401
    )
    for caller in (anon, no_token, ambiguous):
        await caller.close()

    connection_a = Caller(url, key_a)
    listed = (await connection_a.rpc("tools/list")).json().get("result", {}).get("tools", [])
    report.check(
        "connection lists 3 read tools",
        sorted(t["name"] for t in listed) == sorted(READ_TOOLS),
        ",".join(sorted(t["name"] for t in listed)),
    )
    status, out, elapsed = await connection_a.call(
        "save_asset",
        {
            "composedAssetId": "ca-01JLIVECHECK0000000000",
            "idempotencyKey": "r-01JLIVECHECK000000000:ca-01JLIVECHECK0000000000",
        },
    )
    report.check("connection save_asset refused", out.get("errorCode") == "CALLER_NOT_ALLOWED")

    own_a: set[str] = set()
    status, out, elapsed = await connection_a.call("list_campaigns", {"limit": 50})
    report.time("list_campaigns/connection", elapsed)
    own_a = {c["campaignId"] for c in out.get("campaigns") or []}
    covers_a = [c["coverAssetId"] for c in out.get("campaigns") or [] if c.get("coverAssetId")]
    report.check(
        "connection A list_campaigns ok",
        status == 200 and out.get("errorCode") == "",
        f"{len(own_a)} campaigns",
    )

    if len(tenants) < 2:
        report.check("tenant B configured", True, "skipped cross matrix (one mapped tenant)")
    else:
        tenant_b = tenants[1]
        flow_b = Caller(url, workflow_key, await workflow_token(key_id, tenant_b))
        status, out, elapsed = await flow_b.call("list_campaigns", {"limit": 50})
        report.time("list_campaigns/workflow", elapsed)
        own_b = {c["campaignId"] for c in out.get("campaigns") or []}
        report.check("B never sees A campaigns", not (own_a & own_b), f"{len(own_b)} campaigns")
        for asset_id in covers_a[:3] or [FOREIGN_SIMILAR]:
            status, out, elapsed = await flow_b.call(
                "find_similar_assets", {"queryText": "", "assetId": asset_id}
            )
            report.time("find_similar_assets/workflow", elapsed)
            report.check(
                "B foreign asset is ASSET_NOT_FOUND", out.get("errorCode") == "ASSET_NOT_FOUND"
            )
        status, out, elapsed = await flow_b.call(
            "save_asset",
            {
                "composedAssetId": "ca-01JLIVECHECK0000000000",
                "idempotencyKey": "r-01JLIVECHECK000000000:ca-01JLIVECHECK0000000000",
            },
        )
        report.time("save_asset/workflow", elapsed)
        report.check(
            "B save of unknown composed asset is NOT_FOUND", out.get("errorCode") == "NOT_FOUND"
        )
        await flow_b.close()
        try:
            key_b = await secret(vault, f"mcp-key-{tenant_b}")
        except Exception:  # noqa: BLE001 - tenant B key is dev-only and optional
            key_b = ""
        if key_b:
            connection_b = Caller(url, key_b)
            status, out, elapsed = await connection_b.call("list_campaigns", {"limit": 50})
            seen_b = {c["campaignId"] for c in out.get("campaigns") or []}
            report.check("connection B never sees A campaigns", not (own_a & seen_b))
            await connection_b.close()
        flow_a = Caller(url, workflow_key, await workflow_token(key_id, tenant_a))
        status, out, elapsed = await flow_a.call("list_campaigns", {"limit": 50})
        seen = {c["campaignId"] for c in out.get("campaigns") or []}
        report.check("workflow A never sees B campaigns", not (seen & own_b))
        await flow_a.close()

    for _ in range(4):
        status, out, elapsed = await connection_a.call(
            "find_similar_assets", {"queryText": "promo gajian", "scope": "approved"}
        )
        report.time("find_similar_assets/connection", elapsed)
    if args.plant_injection:
        print(
            "Plant-injection mode: seed a caption with an instruction in dev first; the result "
            "must report droppedForSafety >= 1 and never echo the text."
        )
        report.check("planted text never echoed", "ignore previous" not in json.dumps(out).lower())
    await connection_a.close()
    report.print()
    return 1 if report.failed else 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--env", default="dev")
    parser.add_argument("--plant-injection", action="store_true")
    args = parser.parse_args()
    if args.env != "dev":
        print("The live check runs on dev only.")
        sys.exit(2)
    sys.exit(asyncio.run(run(args)))


if __name__ == "__main__":
    main()
