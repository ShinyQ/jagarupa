#!/usr/bin/env python3
"""Build or check infra/data/playbook/manifest.json for the UMKM playbook (008 FR-070).

playbookVersion = pb-<date>-<first 8 hex of sha256 over sorted "<path> <sha256>\n" lines>.
Deterministic: the date and publishedAt are fixed arguments, not the clock.

    python3 infra/data/playbook/build_manifest.py            # write manifest.json
    python3 infra/data/playbook/build_manifest.py --check    # exit 1 when manifest.json is stale
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_DATE = "2026-09-30"


def file_entries(root: Path = HERE) -> list[dict[str, str]]:
    return [
        {
            "path": p.relative_to(root).as_posix(),
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
        }
        for p in sorted((root / "umkm").glob("*.md"))
    ]


def content_hash(files: list[dict[str, str]]) -> str:
    lines = "".join(f"{f['path']} {f['sha256']}\n" for f in sorted(files, key=lambda f: f["path"]))
    return hashlib.sha256(lines.encode("utf-8")).hexdigest()


def build(root: Path = HERE, date: str = DEFAULT_DATE) -> dict:
    files = file_entries(root)
    return {
        "playbookVersion": f"pb-{date.replace('-', '')}-{content_hash(files)[:8]}",
        "files": files,
        "publishedAt": f"{date}T00:00:00Z",
    }


def render(manifest: dict) -> str:
    return json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", default=DEFAULT_DATE, help="publish date YYYY-MM-DD")
    parser.add_argument("--check", action="store_true", help="fail when manifest.json differs")
    args = parser.parse_args()
    target = HERE / "manifest.json"
    text = render(build(HERE, args.date))
    if args.check:
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            print("manifest.json is stale; run build_manifest.py", file=sys.stderr)
            return 1
        print("manifest.json is up to date")
        return 0
    target.write_text(text, encoding="utf-8")
    print(json.loads(text)["playbookVersion"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
