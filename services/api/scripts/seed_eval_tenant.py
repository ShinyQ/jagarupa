"""Seed the eval tenant `t-jr-eval` from a golden set version (feature 016 T018, FR-006).

Idempotent. Uses the normal 003 library ingestion, 004 brand kit run and regulated profile, like
the demo seed scripts, then prints which products are runnable. `--upload-photos` first uploads the
delivered photo files of the version folder to `assets/platform/eval/golden/<version>/photos/`.
`--lock` records the checksum of a released version in `evals/golden/released.lock.json`.

Usage:
  uv run python -m scripts.seed_eval_tenant [--version v1] [--upload-photos] [--wait-seconds 300]
  uv run python -m scripts.seed_eval_tenant --lock v1
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

from app.core.config import get_settings
from app.eval.golden import GoldenSetRepository, validate


def lock(version: str) -> int:
    repo = GoldenSetRepository()
    golden = repo.load(version)
    if not golden.released:
        print(f"{version} is not released (set released: true first)")
        return 1
    current = repo.lock()
    current[version] = golden.sha256
    errors = validate(golden, current)
    if errors:
        print("\n".join(errors))
        return 1
    path = repo.root / "released.lock.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["versions"] = current
    path.write_text(json.dumps(data, indent=4) + "\n", encoding="utf-8")
    print(f"{version} locked at {golden.sha256}")
    return 0


async def seed(version: str | None, upload: bool, wait_seconds: int) -> int:
    from app.eval.seed import EvalTenantSeeder
    from app.services import Services

    repo = GoldenSetRepository()
    golden = repo.resolve(version)
    errors = validate(golden, repo.lock())
    if errors:
        print("\n".join(errors))
        return 1
    services = Services.from_cosmos(get_settings())
    try:
        if services.eval is None:
            print("eval stores are not configured")
            return 1
        seeder = EvalTenantSeeder(services, services.eval.repo, services.eval_blobs)
        if upload:
            uploaded = await seeder.upload_photos(golden, golden.path.parent / "photos")
            print(f"uploaded {len(uploaded)} photos")
        report = await seeder.seed(golden, wait_seconds)
        print("\n".join(report.lines()))
    finally:
        await services.close()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--version", default=None)
    parser.add_argument("--upload-photos", action="store_true")
    parser.add_argument("--wait-seconds", type=int, default=300)
    parser.add_argument("--lock", default=None, metavar="VERSION")
    args = parser.parse_args()
    if args.lock:
        return lock(args.lock)
    return asyncio.run(seed(args.version, args.upload_photos, args.wait_seconds))


if __name__ == "__main__":
    sys.exit(main())
