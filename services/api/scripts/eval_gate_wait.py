"""Post-deploy gate wait (feature 016 T044, FR-034). Used by the deploy workflow after the api
deploy: polls the `eval_gate` document `eg-<codeVersion>` in Cosmos `tenants` partition
`_platform` with DefaultAzureCredential (CI OIDC identity, Cosmos data reader) and exits 1 when
the gate is `failed` or still missing after the timeout.

Usage: `uv run python -m scripts.eval_gate_wait --code-version <sha> [--timeout 1200]`
"""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
import time

from app.core.config import get_settings


async def read_gate(code_version: str) -> dict | None:
    from azure.cosmos.aio import CosmosClient
    from azure.cosmos.exceptions import CosmosResourceNotFoundError
    from azure.identity.aio import DefaultAzureCredential

    settings = get_settings()
    async with DefaultAzureCredential() as credential:
        async with CosmosClient(settings.azure_cosmos_endpoint, credential=credential) as client:
            container = client.get_database_client(
                settings.azure_cosmos_database
            ).get_container_client(settings.cosmos_container_tenants)
            try:
                return await container.read_item(f"eg-{code_version}", partition_key="_platform")
            except CosmosResourceNotFoundError:
                return None


async def wait(code_version: str, timeout: float, interval: float) -> int:
    deadline = time.monotonic() + timeout
    while True:
        gate = await read_gate(code_version)
        if gate is not None:
            result = gate.get("result")
            print(
                f"eval gate {code_version}: {result} "
                f"({gate.get('mustRefuseCorrect')}/{gate.get('mustRefuseTotal')}, "
                f"eval run {gate.get('evalRunId')})"
            )
            for failure in gate.get("failures") or []:
                print(f"  {failure.get('briefId')}: {failure.get('reason')}")
            return 0 if result == "passed" else 1
        if time.monotonic() >= deadline:
            print(f"eval gate {code_version}: missing after {int(timeout)} s")
            return 1
        await asyncio.sleep(interval)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--code-version", required=True)
    parser.add_argument("--timeout", type=float, default=1200)
    parser.add_argument("--interval", type=float, default=30)
    args = parser.parse_args()
    version = args.code_version.strip().lower()
    if not re.fullmatch(r"[0-9a-f]{7,40}", version):
        print("--code-version must be a git SHA")
        return 2
    if not get_settings().azure_cosmos_endpoint:
        print("AZURE_COSMOS_ENDPOINT is not set")
        return 2
    return asyncio.run(wait(version, args.timeout, args.interval))


if __name__ == "__main__":
    sys.exit(main())
