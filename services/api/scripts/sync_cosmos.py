"""
Sync Cosmos DB: create database + containers and reconcile indexing policies.

Idempotent and safe to run repeatedly.

Usage:
    cd services/api
    uv run python -m scripts.sync_cosmos
    uv run python -m scripts.sync_cosmos --dry-run
    uv run python -m scripts.sync_cosmos --no-apply-policy
"""

from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import dataclass, field
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_DEFAULT_INCLUDED = [{"path": "/*"}]
_DEFAULT_EXCLUDED = [{"path": '/"_etag"/?'}]


def _policy(
    *,
    excluded_paths: list[str] | None = None,
    composite_indexes: list[list[dict[str, str]]] | None = None,
) -> dict[str, Any]:
    excluded = list(_DEFAULT_EXCLUDED)
    for path in excluded_paths or []:
        excluded.append({"path": path})

    policy: dict[str, Any] = {
        "indexingMode": "consistent",
        "automatic": True,
        "includedPaths": _DEFAULT_INCLUDED,
        "excludedPaths": excluded,
    }
    if composite_indexes:
        policy["compositeIndexes"] = composite_indexes
    return policy


@dataclass(frozen=True)
class ContainerSpec:
    name: str
    partition_key_path: str
    description: str
    indexing_policy: dict[str, Any] = field(default_factory=lambda: _policy())


def _specs(settings) -> list[ContainerSpec]:
    return [
        ContainerSpec(
            name=settings.cosmos_chat_container,
            partition_key_path=settings.cosmos_partition_key_path,
            description="Chat message history, partitioned per conversation.",
            indexing_policy=_policy(
                excluded_paths=['/"message"/?'],
                composite_indexes=[
                    [
                        {"path": "/conversationId", "order": "ascending"},
                        {"path": "/timestamp", "order": "ascending"},
                    ],
                    [
                        {"path": "/conversationId", "order": "ascending"},
                        {"path": "/timestamp", "order": "descending"},
                    ],
                ],
            ),
        ),
        ContainerSpec(
            name=settings.cosmos_threads_container,
            partition_key_path="/userId",
            description="Chat thread metadata per user.",
            indexing_policy=_policy(
                composite_indexes=[
                    [
                        {"path": "/userId", "order": "ascending"},
                        {"path": "/updatedAt", "order": "descending"},
                    ]
                ],
            ),
        ),
        ContainerSpec(
            name=settings.cosmos_thread_files_container,
            partition_key_path="/threadId",
            description="Thread-scoped Foundry file-search resources and uploaded file metadata.",
        ),
        ContainerSpec(
            name=settings.cosmos_agents_container,
            partition_key_path="/name",
            description="User-managed agent definitions (excludes built-in default).",
        ),
        ContainerSpec(
            name=settings.cosmos_usage_container,
            partition_key_path="/userId",
            description="Per-turn chat usage/telemetry for logs and analytics.",
            indexing_policy=_policy(
                excluded_paths=['/"input"/?', '/"output"/?'],
                composite_indexes=[
                    [
                        {"path": "/userId", "order": "ascending"},
                        {"path": "/timestamp", "order": "descending"},
                    ]
                ],
            ),
        ),
        ContainerSpec(
            name=settings.cosmos_users_container,
            partition_key_path="/id",
            description="User directory (name/email/role/status) for the Users page.",
        ),
    ]


def _canonical_policy(policy: dict[str, Any]) -> dict[str, Any]:
    def _sorted_paths(items: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
        return sorted(
            ({"path": item.get("path")} for item in (items or []) if item.get("path")),
            key=lambda item: item["path"],
        )

    def _canon_composites(
        items: list[list[dict[str, str]]] | None,
    ) -> list[list[dict[str, str]]]:
        inner = [
            [{"path": part["path"], "order": part.get("order", "ascending")} for part in idx]
            for idx in (items or [])
        ]
        return sorted(inner, key=lambda item: str(item))

    return {
        "indexingMode": policy.get("indexingMode", "consistent"),
        "automatic": policy.get("automatic", True),
        "includedPaths": _sorted_paths(policy.get("includedPaths")),
        "excludedPaths": _sorted_paths(policy.get("excludedPaths")),
        "compositeIndexes": _canon_composites(policy.get("compositeIndexes")),
    }


def _policies_equal(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return _canonical_policy(a) == _canonical_policy(b)


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Sync Cosmos DB database, containers, and indexing policies."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print plan without mutating anything.",
    )
    parser.add_argument(
        "--no-apply-policy",
        dest="apply_policy",
        action="store_false",
        help="Do not reconcile indexing policies on existing containers.",
    )
    parser.set_defaults(apply_policy=True)
    return parser.parse_args(argv)


def sync_cosmos(
    *,
    dry_run: bool = False,
    apply_policy: bool = True,
    verbose: bool = True,
) -> int:
    settings = get_settings()

    if settings.skip_database:
        if verbose:
            print("Skipping Cosmos sync: SKIP_DATABASE=true")
        return 0

    if not settings.cosmos_db_url:
        if verbose:
            print("ERROR: COSMOS_DB_URL must be set.", file=sys.stderr)
        return 2

    if not settings.cosmos_db_key:
        # Managed-identity mode: data-plane RBAC cannot create databases/containers,
        # so provisioning is done out-of-band (Bicep). Skip the sync gracefully.
        if verbose:
            print(
                "Skipping Cosmos sync: no account key (Managed Identity). "
                "Containers are provisioned by infrastructure (Bicep)."
            )
        return 0

    try:
        from azure.cosmos import CosmosClient, PartitionKey
        from azure.cosmos.exceptions import CosmosHttpResponseError
    except ImportError:
        if verbose:
            print("ERROR: azure-cosmos is not installed. Run `uv sync`.", file=sys.stderr)
        return 2

    client = CosmosClient(settings.cosmos_db_url, credential=settings.cosmos_db_key)

    if verbose:
        print(f"Target account : {settings.cosmos_db_url}")
        print(f"Database       : {settings.cosmos_db_database}")
        if dry_run:
            print("Mode           : DRY-RUN (no writes)")

    try:
        if dry_run:
            db = client.get_database_client(settings.cosmos_db_database)
            db.read()
            if verbose:
                print(f"  ✓ database exists: {db.id}")
        else:
            db = client.create_database_if_not_exists(id=settings.cosmos_db_database)
            if verbose:
                print(f"  ✓ database ready: {db.id}")
    except CosmosHttpResponseError as exc:
        if dry_run and exc.status_code == 404:
            if verbose:
                print(f"  + would create database: {settings.cosmos_db_database}")
            return 0
        if verbose:
            print(f"  ✗ database op failed: {exc.message}", file=sys.stderr)
        return 1

    exit_code = 0
    for spec in _specs(settings):
        try:
            container = db.get_container_client(spec.name)
            existing = container.read()
        except CosmosHttpResponseError as exc:
            if exc.status_code != 404:
                if verbose:
                    print(f"  ✗ {spec.name} read failed: {exc.message}", file=sys.stderr)
                exit_code = 1
                continue

            if dry_run:
                if verbose:
                    print(
                        f"  + would create container: {spec.name} (pk={spec.partition_key_path})"
                    )
                continue
            try:
                db.create_container(
                    id=spec.name,
                    partition_key=PartitionKey(path=spec.partition_key_path),
                    indexing_policy=spec.indexing_policy,
                )
                if verbose:
                    print(
                        f"  + created container: {spec.name} (pk={spec.partition_key_path})"
                    )
            except CosmosHttpResponseError as create_exc:
                if verbose:
                    print(
                        f"  ✗ {spec.name} create failed: {create_exc.message}",
                        file=sys.stderr,
                    )
                exit_code = 1
            continue

        existing_pk = existing.get("partitionKey", {}).get("paths", [None])[0]
        if existing_pk != spec.partition_key_path:
            if verbose:
                print(
                    f"  ! container '{spec.name}' exists with partition key "
                    f"'{existing_pk}' (expected '{spec.partition_key_path}') — leaving as-is."
                )
        else:
            if verbose:
                print(f"  ✓ container exists: {spec.name} (pk={existing_pk})")

        if not apply_policy:
            continue

        existing_policy = existing.get("indexingPolicy", {})
        if _policies_equal(existing_policy, spec.indexing_policy):
            if verbose:
                print("    · indexing policy up-to-date")
            continue

        if dry_run:
            if verbose:
                print(f"    ~ would update indexing policy on {spec.name}")
            continue

        try:
            db.replace_container(
                container=spec.name,
                partition_key=PartitionKey(path=existing_pk or spec.partition_key_path),
                indexing_policy=spec.indexing_policy,
            )
            if verbose:
                print(f"    ~ updated indexing policy on {spec.name}")
        except CosmosHttpResponseError as exc:
            if verbose:
                print(f"    ✗ {spec.name} policy update failed: {exc.message}", file=sys.stderr)
            exit_code = 1

    return exit_code


def sync_cosmos_startup_bootstrap() -> None:
    """Best-effort startup bootstrap; never crashes app startup."""
    code = sync_cosmos(dry_run=False, apply_policy=True, verbose=False)
    if code == 0:
        logger.info("Cosmos bootstrap completed.")
    elif code == 2:
        logger.info("Cosmos bootstrap skipped (not configured or DB disabled).")
    else:
        logger.warning("Cosmos bootstrap finished with non-zero status: %s", code)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv if argv is not None else sys.argv[1:])
    return sync_cosmos(
        dry_run=args.dry_run,
        apply_policy=args.apply_policy,
        verbose=True,
    )


if __name__ == "__main__":
    sys.exit(main())
