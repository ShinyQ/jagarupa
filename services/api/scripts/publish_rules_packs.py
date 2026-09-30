"""Publish the rules packs in `rules_packs/` to Cosmos `rules_packs` (feature 008, T012).

Validates every pack (schema, evaluator params, ids, tighten-only extensions, blocklist flags,
em dashes), diffs against the published versions (a dry run prints the diff), writes new versions
immutably with fingerprint and publish metadata (`RULES_PACK_VERSION_EXISTS`,
`RULES_PACK_VERSION_NOT_INCREASING`) and bumps `_meta.publishSeq` so the api reloads within 60 s.

`--write-blocklists` regenerates the `rules-packs` section of
`infra/data/blocklists/jr-id-terms.txt` from blocklist-flagged lexicons (owned and applied by the
002 step 10_blocklists); `--sync-blocklists` then runs that step for immediate effect.

Usage:
  uv run python -m scripts.publish_rules_packs --validate-only
  uv run python -m scripts.publish_rules_packs --dry-run
  uv run python -m scripts.publish_rules_packs --write-blocklists [--sync-blocklists]
Keyless: DefaultAzureCredential with the Cosmos DB Built-in Data Contributor role.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import importlib.util
import os
import sys
from pathlib import Path

from app.rules.publish import BLOCKLIST_FILE, REPO_ROOT, publish, write_blocklist
from app.rules.store import local_pack_bodies
from app.rules.validate import validate_packs


def _publisher() -> str:
    return (os.environ.get("JR_OPERATOR") or os.environ.get("USER") or getpass.getuser())[:80]


def sync_blocklists() -> str:
    """Run the 002 blocklist step (jrhooks) with the azd environment."""
    hooks_dir = REPO_ROOT / "infra" / "hooks"
    sys.path.insert(0, str(hooks_dir))
    from jrhooks import context

    step = hooks_dir / "jrhooks" / "steps" / "10_blocklists.py"
    spec = importlib.util.spec_from_file_location("jr_step_10_blocklists", step)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.run(context.load())
    return f"{result.get('status')}: {result.get('summary')}"


async def _publish(dry_run: bool) -> int:
    from app.core.config import get_settings
    from app.db.cosmos import CosmosDb
    from app.rules.store import CosmosPackRepository

    settings = get_settings()
    if not settings.azure_cosmos_endpoint:
        print("AZURE_COSMOS_ENDPOINT not set: validated only, nothing published")
        return 0
    db = CosmosDb.connect(settings)
    try:
        plan = await publish(
            CosmosPackRepository(db["rules_packs"]),
            local_pack_bodies(),
            published_by=_publisher(),
            dry_run=dry_run,
        )
    finally:
        await db.close()
    for error in plan.errors:
        print(error)
    for doc in plan.new:
        print(f"{'would publish' if dry_run else 'published'} {doc['packId']}@{doc['version']}")
    print(f"unchanged {len(plan.unchanged)}, new {len(plan.new)}, errors {len(plan.errors)}")
    return 0 if plan.ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="print the diff, write nothing")
    parser.add_argument("--write-blocklists", action="store_true")
    parser.add_argument("--sync-blocklists", action="store_true")
    parser.add_argument("--blocklist-file", type=Path, default=BLOCKLIST_FILE)
    args = parser.parse_args(argv)

    bodies = local_pack_bodies()
    errors = validate_packs(bodies)
    for error in errors:
        print(error)
    if errors:
        print(f"RULES_PACK_INVALID: {len(errors)} error(s); nothing published")
        return 1
    print(f"validated {len(bodies)} pack(s)")
    if args.write_blocklists:
        changed = write_blocklist(bodies, args.blocklist_file)
        print(f"blocklist section {'updated' if changed else 'unchanged'}")
        if changed and args.sync_blocklists:
            print(f"blocklist sync {sync_blocklists()}")
    if args.validate_only:
        return 0
    return asyncio.run(_publish(args.dry_run))


if __name__ == "__main__":
    sys.exit(main())
