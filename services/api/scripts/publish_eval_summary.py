"""Publish (or delete) one eval summary for the brand health eval tile (feature 013, T054).

Feature 016 will publish summaries itself; until then this writes a summary file into Cosmos
`jr/tenants` partition `_platform` (`type: eval_summary`, `id: ev-<evalRunId>`) for testing on
`dev`. The file is validated strictly against `eval-summary.v1.schema.json` first; it must carry no
tenant ids, run ids, brief text or image URLs (the schema has no such fields).

    uv run python -m scripts.publish_eval_summary path/to/summary.json --dry-run
    uv run python -m scripts.publish_eval_summary path/to/summary.json
    uv run python -m scripts.publish_eval_summary --delete ev-2026-10-02-v1-a1b2c3
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from app.health.config import EVAL_SCHEMA, load_json
from app.health.sources import PLATFORM_PARTITION


def validate(doc: dict[str, Any]) -> list[str]:
    validator = Draft202012Validator(load_json(EVAL_SCHEMA), format_checker=FormatChecker())
    return [f"{list(e.path)}: {e.message}" for e in validator.iter_errors(doc)]


async def _container() -> tuple[Any, Any]:
    from app.core.config import get_settings
    from app.db.cosmos import CosmosDb

    db = CosmosDb.connect(get_settings())
    return db, db["tenants"]


async def publish(doc: dict[str, Any]) -> None:
    db, container = await _container()
    try:
        await container.upsert_item(doc)
    finally:
        await db.close()


async def delete(doc_id: str) -> bool:
    from azure.cosmos.exceptions import CosmosResourceNotFoundError

    db, container = await _container()
    try:
        await container.delete_item(doc_id, partition_key=PLATFORM_PARTITION)
        return True
    except CosmosResourceNotFoundError:
        return False
    finally:
        await db.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", nargs="?", type=Path, help="eval summary JSON file")
    parser.add_argument("--dry-run", action="store_true", help="validate only, write nothing")
    parser.add_argument("--delete", metavar="ID", help="delete the summary with this id")
    args = parser.parse_args(argv)
    if args.delete:
        if not args.delete.startswith("ev-"):
            print("--delete expects an eval summary id (ev-...)", file=sys.stderr)
            return 2
        if args.dry_run:
            print(f"would delete {args.delete} from tenants/{PLATFORM_PARTITION}")
            return 0
        found = asyncio.run(delete(args.delete))
        print(f"{args.delete}: {'deleted' if found else 'not found'}")
        return 0
    if args.file is None:
        parser.error("a summary file or --delete is required")
    doc = json.loads(args.file.read_text(encoding="utf-8"))
    errors = validate(doc)
    if errors:
        print("invalid eval summary:", *errors[:10], sep="\n  ", file=sys.stderr)
        return 1
    if args.dry_run:
        print(f"valid: {doc['id']} ({doc['status']}, dataset {doc['datasetVersion']})")
        return 0
    asyncio.run(publish(doc))
    print(f"published {doc['id']} to tenants/{PLATFORM_PARTITION}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
