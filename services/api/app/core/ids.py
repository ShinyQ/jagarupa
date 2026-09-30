"""Id and time helpers."""

from __future__ import annotations

import base64
import hashlib
import os
import time
from datetime import UTC, datetime

_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def ulid() -> str:
    """26 char Crockford base32 ULID (48-bit ms timestamp + 80 random bits)."""
    value = (int(time.time() * 1000) << 80) | int.from_bytes(os.urandom(10), "big")
    chars = []
    for _ in range(26):
        chars.append(_CROCKFORD[value & 31])
        value >>= 5
    return "".join(reversed(chars))


def user_id_for(issuer: str, subject: str) -> str:
    """`u-` + base32(sha256(iss|sub))[:26] lowercase (research R3)."""
    digest = hashlib.sha256(f"{issuer}|{subject}".encode()).digest()
    return "u-" + base64.b32encode(digest).decode().rstrip("=").lower()[:26]


def utcnow() -> datetime:
    return datetime.now(UTC)


def iso(dt: datetime | None = None) -> str:
    return (dt or utcnow()).astimezone(UTC).isoformat().replace("+00:00", "Z")
