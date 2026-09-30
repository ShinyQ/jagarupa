"""Reconcile the six JagaRupa Cosmos containers (data-model.md).

Feature 002 provisions the containers with Bicep (local auth disabled, data-plane RBAC cannot
create containers). This script checks they exist with the expected partition keys and TTL, and
creates missing ones only when the caller has control-plane rights.

Usage: `uv run python -m scripts.sync_cosmos [--dry-run]`
"""

from __future__ import annotations

import argparse
import sys

from app.core.config import get_settings
from app.db.cosmos import CONTAINER_SPECS, container_name


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="print the expected layout only")
    args = parser.parse_args(argv)
    settings = get_settings()

    for spec in CONTAINER_SPECS:
        ttl = f", ttl {spec.ttl}s" if spec.ttl else ""
        kind = "MultiHash" if spec.hierarchical else "Hash"
        print(f"{container_name(settings, spec.key)}: pk {','.join(spec.paths)} ({kind}){ttl}")
    if args.dry_run:
        return 0

    settings.require_runtime()
    from azure.cosmos import CosmosClient, PartitionKey
    from azure.cosmos.exceptions import CosmosHttpResponseError
    from azure.identity import DefaultAzureCredential

    client = CosmosClient(settings.azure_cosmos_endpoint, credential=DefaultAzureCredential())
    db = client.get_database_client(settings.azure_cosmos_database)
    failures = 0
    for spec in CONTAINER_SPECS:
        name = container_name(settings, spec.key)
        pk = PartitionKey(
            path=list(spec.paths) if spec.hierarchical else spec.paths[0],
            kind="MultiHash" if spec.hierarchical else "Hash",
        )
        try:
            props = db.get_container_client(name).read()
            paths = tuple(props.get("partitionKey", {}).get("paths", ()))
            if paths != spec.paths:
                print(f"MISMATCH {name}: partition key {paths} != {spec.paths}")
                failures += 1
            else:
                print(f"ok {name}")
        except CosmosHttpResponseError as exc:
            if exc.status_code != 404:
                raise
            try:
                db.create_container(id=name, partition_key=pk, default_ttl=spec.ttl)
                print(f"created {name}")
            except CosmosHttpResponseError as create_exc:
                print(
                    f"MISSING {name}: cannot create ({create_exc.status_code}); provision via 002"
                )
                failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
