"""Print the frozen MCP tool list or its hash (contracts/mcp/tools.sha256).

uv run python -m scripts.export_tools --hash-only
uv run python -m scripts.export_tools --write-hash
"""

from __future__ import annotations

import argparse
import json
import sys

from app.contracts import contracts_dir, load_contracts, normalize, tools_hash


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contracts-dir", default="")
    parser.add_argument("--hash-only", action="store_true", help="print only the sha256")
    parser.add_argument("--write-hash", action="store_true", help="write tools.sha256")
    args = parser.parse_args(argv)

    directory = contracts_dir(args.contracts_dir)
    tools = [contract.raw for contract in load_contracts(directory).values()]
    digest = tools_hash(tools)
    if args.write_hash:
        (directory / "tools.sha256").write_text(digest + "\n", encoding="utf-8")
    if args.hash_only or args.write_hash:
        print(digest)
    else:
        print(json.dumps(normalize(tools), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
