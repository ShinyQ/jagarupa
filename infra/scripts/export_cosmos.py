"""Export Cosmos containers (except `events`) to JSONL before teardown. Keyless (az login)."""

from __future__ import annotations

import argparse
import json
import os
import sys
from email.utils import formatdate
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hooks"))
from jrhooks.azure import token  # noqa: E402

CONTAINERS = ["tenants", "users", "runs", "usage_ledger", "audit", "brands", "assets", "approvals"]


def export(endpoint: str, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    tok = token(f"{endpoint.rstrip('/').replace(':443', '')}/.default")
    for container in CONTAINERS:
        headers = {
            "Authorization": f"type=aad&ver=1.0&sig={tok}",
            "x-ms-version": "2018-12-31",
            "x-ms-documentdb-query-enablecrosspartition": "true",
            "x-ms-max-item-count": "500",
        }
        url = f"{endpoint.rstrip('/')}/dbs/jr/colls/{container}/docs"
        count = 0
        with (out / f"{container}.jsonl").open("w", encoding="utf-8") as fh:
            continuation = None
            while True:
                h = dict(headers, **{"x-ms-date": formatdate(usegmt=True)})
                if continuation:
                    h["x-ms-continuation"] = continuation
                resp = httpx.get(url, headers=h, timeout=60)
                if resp.status_code == 404:
                    break
                resp.raise_for_status()
                for doc in resp.json().get("Documents", []):
                    fh.write(json.dumps(doc, ensure_ascii=False) + "\n")
                    count += 1
                continuation = resp.headers.get("x-ms-continuation")
                if not continuation:
                    break
        print(f"{container}: {count} documents")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--endpoint", default=os.environ.get("AZURE_COSMOS_ENDPOINT", ""))
    args = parser.parse_args()
    if not args.endpoint:
        print("AZURE_COSMOS_ENDPOINT is required", file=sys.stderr)
        return 2
    export(args.endpoint, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
