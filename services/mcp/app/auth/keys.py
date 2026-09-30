"""Workflow API keys (MCP_API_KEYS), compared in constant time over SHA-256 digests."""

from __future__ import annotations

import hashlib
import hmac


def key_digest(key: str) -> bytes:
    return hashlib.sha256(key.encode("utf-8")).digest()


class KeyRing:
    """Workflow keys; a comma list in MCP_API_KEYS gives a `new,old` rotation window."""

    def __init__(self, keys: list[str]) -> None:
        self._digests = [key_digest(key) for key in keys if key]

    @property
    def digests(self) -> frozenset[bytes]:
        return frozenset(self._digests)

    def matches(self, presented: str) -> bool:
        if not presented:
            return False
        digest = key_digest(presented)
        matched = False
        # Compare against every key so timing does not reveal which one matched.
        for candidate in self._digests:
            matched |= hmac.compare_digest(digest, candidate)
        return matched
