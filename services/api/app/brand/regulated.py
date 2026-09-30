"""Regulated profile checks (research R14, FR-048 to FR-052). Formats come from
`config/brand/regulated.yaml` (UNVERIFIED: advice, not legal clearance); status is derived at read
time (`valid`, `expiring` within the reminder window, `expired`, `none`), so no scheduler exists."""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from app.brand.models import (
    BrandRegulated,
    HalalCertificateIn,
    HalalStatus,
    ProductRegulated,
    RegistrationIn,
    RegistrationView,
)


class FormatInvalid(Exception):
    def __init__(self, items: list[dict[str, str]]) -> None:
        super().__init__(f"{len(items)} invalid items")
        self.items = items


def today() -> date:
    return date.today()


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def normalize_registration(kind: str, number: str, rules: dict[str, Any]) -> str | None:
    spec = rules["registrations"][kind]
    text = re.sub(r"\s+", " ", number.strip().upper())
    match = re.match(spec["pattern"], text)
    if not match:
        return None
    return spec["normalized"].format(digits=match.group(int(spec["group"])))


def check_halal_number(
    issuer: str, number: str, rules: dict[str, Any]
) -> tuple[str | None, str | None]:
    """(normalized number or None, warning code or None)."""
    spec = rules["halal"][issuer]
    text = re.sub(r"\s+", "", number.strip().upper())
    if not re.match(spec["pattern"], text):
        return None, None
    return text, spec.get("warning")


def cert_status(expires_at: str, reminder_days: int, now: date | None = None) -> str:
    now = now or today()
    expiry = _parse_date(expires_at)
    if expiry is None or expiry < now:
        return "expired"
    return "expiring" if expiry <= now + timedelta(days=reminder_days) else "valid"


def validate_put(
    certificates: list[HalalCertificateIn],
    registrations: list[RegistrationIn],
    *,
    known_skus: set[str],
    known_assets: set[str],
    rules: dict[str, Any],
    now: date | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, str]]]:
    """Normalized certificates, registrations and warnings; raises FormatInvalid with every item."""
    now = now or today()
    problems: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    certs: list[dict[str, Any]] = []
    for n, cert in enumerate(certificates):
        path = f"halalCertificates[{n}]"
        number, warning = check_halal_number(cert.issuer, cert.number, rules)
        if number is None:
            problems.append(
                {
                    "path": f"{path}.number",
                    "reason": "format",
                    "expected": rules["halal"][cert.issuer]["expected"],
                }
            )
        if warning:
            warnings.append({"code": warning, "path": f"{path}.number"})
        expiry = _parse_date(cert.expiresAt)
        if expiry is None or expiry <= now:
            problems.append(
                {
                    "path": f"{path}.expiresAt",
                    "reason": "expired_or_invalid",
                    "expected": "date after today",
                }
            )
        if cert.issuedAt and _parse_date(cert.issuedAt) is None:
            problems.append(
                {"path": f"{path}.issuedAt", "reason": "invalid_date", "expected": "YYYY-MM-DD"}
            )
        for m, sku in enumerate(cert.skuClusterIds):
            if sku not in known_skus:
                problems.append(
                    {
                        "path": f"{path}.skuClusterIds[{m}]",
                        "reason": "unknown_product",
                        "expected": "a product of this shop",
                    }
                )
        if cert.photoAssetId and cert.photoAssetId not in known_assets:
            problems.append(
                {
                    "path": f"{path}.photoAssetId",
                    "reason": "unknown_asset",
                    "expected": "a photo of this shop",
                }
            )
        certs.append(
            {
                "certId": cert.certId,
                "number": number or cert.number,
                "issuer": cert.issuer,
                "issuedAt": cert.issuedAt,
                "expiresAt": cert.expiresAt[:10],
                "skuClusterIds": list(dict.fromkeys(cert.skuClusterIds)),
                "photoAssetId": cert.photoAssetId,
                "verified": False,
            }
        )
    regs: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for n, reg in enumerate(registrations):
        path = f"registrations[{n}]"
        number = normalize_registration(reg.type, reg.number, rules)
        if number is None:
            problems.append(
                {
                    "path": f"{path}.number",
                    "reason": "format",
                    "expected": rules["registrations"][reg.type]["expected"],
                }
            )
        if reg.skuClusterId not in known_skus:
            problems.append(
                {
                    "path": f"{path}.skuClusterId",
                    "reason": "unknown_product",
                    "expected": "a product of this shop",
                }
            )
        key = (reg.skuClusterId, reg.type)
        if key in seen:
            problems.append(
                {"path": path, "reason": "duplicate", "expected": "one number per product and type"}
            )
        seen.add(key)
        regs.append(
            {
                "skuClusterId": reg.skuClusterId,
                "type": reg.type,
                "number": number or reg.number,
                "verified": False,
            }
        )
    if problems:
        raise FormatInvalid(problems)
    return certs, regs, warnings


def products_status(
    doc: BrandRegulated | None,
    sku_names: dict[str, str | None],
    rules: dict[str, Any],
    *,
    include_all: bool = True,
    now: date | None = None,
) -> list[ProductRegulated]:
    """Per-product halal status and registrations (the best certificate wins)."""
    reminder = int(rules.get("reminderDays", 30))
    order = {"valid": 0, "expiring": 1, "expired": 2}
    by_sku: dict[str, ProductRegulated] = {}
    skus = set(sku_names) if include_all else set()
    if doc is not None:
        for cert in doc.halalCertificates:
            skus.update(cert.skuClusterIds)
        skus.update(r.skuClusterId for r in doc.registrations)
    for sku in sorted(skus):
        by_sku[sku] = ProductRegulated(
            skuClusterId=sku, name=sku_names.get(sku), halal=HalalStatus(status="none")
        )
    if doc is None:
        return list(by_sku.values())
    for cert in doc.halalCertificates:
        status = cert_status(cert.expiresAt, reminder, now)
        for sku in cert.skuClusterIds:
            current = by_sku[sku].halal
            if current.status == "none" or order[status] < order[current.status]:
                by_sku[sku].halal = HalalStatus(
                    status=status,
                    certNumber=cert.number,
                    issuer=cert.issuer,
                    expiresAt=cert.expiresAt,
                )
    for reg in doc.registrations:
        by_sku[reg.skuClusterId].registrations.append(
            RegistrationView(type=reg.type, number=reg.number)
        )
    return list(by_sku.values())


def reminders(
    doc: BrandRegulated | None, rules: dict[str, Any], now: date | None = None
) -> list[dict[str, str]]:
    if doc is None:
        return []
    out = []
    for cert in doc.halalCertificates:
        status = cert_status(cert.expiresAt, int(rules.get("reminderDays", 30)), now)
        if status in ("expiring", "expired"):
            out.append({"certId": cert.certId, "expiresAt": cert.expiresAt, "status": status})
    return out
