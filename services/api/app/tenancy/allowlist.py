"""Seller allowlist (FR-011b, research R4).

`SELLER_ALLOWLIST` is comma separated: exact emails (`sari@example.com`) and whole domains
(`@example.com`), case-insensitive. Only verified emails match.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SellerAllowlist:
    emails: frozenset[str]
    domains: frozenset[str]

    @classmethod
    def parse(cls, raw: str) -> SellerAllowlist:
        emails: set[str] = set()
        domains: set[str] = set()
        for item in raw.split(","):
            entry = item.strip().lower()
            if not entry:
                continue
            if entry.startswith("@") and len(entry) > 1:
                domains.add(entry[1:])
            elif "@" in entry:
                emails.add(entry)
        return cls(frozenset(emails), frozenset(domains))

    def allows(self, email: str, email_verified: bool) -> bool:
        if not email_verified:
            return False
        normalized = email.strip().lower()
        if normalized.count("@") != 1:
            return False
        if normalized in self.emails:
            return True
        return normalized.split("@", 1)[1] in self.domains
