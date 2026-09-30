"""RFC 8785 (JSON Canonicalization Scheme) form and SHA-256 hash of audit entries (research R8).

The hash covers every field of the stored entry except `hash` itself and Cosmos system fields
(`_etag`, `_ts`, `_rid`, `_self`, `_attachments`), so a third party can recompute it from an
export without JagaRupa code.
"""

from __future__ import annotations

import hashlib
from typing import Any

import rfc8785

GENESIS_PREV_HASH = "0" * 64
EXCLUDED = frozenset({"hash", "_etag", "_ts", "_rid", "_self", "_attachments", "_lsn"})


def hashable(entry: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in entry.items() if k not in EXCLUDED and not k.startswith("_")}


def canonical_bytes(value: Any) -> bytes:
    return rfc8785.dumps(value)


def entry_hash(entry: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_bytes(hashable(entry))).hexdigest()


def digest(entries: list[dict[str, Any]]) -> str:
    """sha256 over the concatenated canonical forms (genesis digest of unchained entries)."""
    h = hashlib.sha256()
    for entry in entries:
        h.update(canonical_bytes(hashable(entry)))
    return h.hexdigest()
