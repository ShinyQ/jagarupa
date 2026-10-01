"""Golden set loader and validator (feature 016 T014, FR-001 to FR-007, research R16).

Versions live in `evals/golden/<version>/golden-set.yaml` (schema `golden-set.v1`). Validation
checks the schema, the 15 plus 5 brief counts, category and channel coverage, the must-refuse rule
ids (each id exists in the 008 pack registry or, as a secondary source, the 006 seed rules, and at
least one per brief is a 008 rule), that channels exist in the channel pack catalog, photo consent,
and that released versions match their checksum lock (`evals/golden/released.lock.json`).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator, FormatChecker

from app.core.config import SERVICE_ROOT
from app.core.errors import JrError
from app.eval.config import EVAL_ROOT

GOLDEN_SET_ID = "jr-golden-umkm"
PENDING_SHA256 = "0" * 64
SCHEMA_NAME = "golden-set.v1.schema.json"
REPO_CONTRACTS = SERVICE_ROOT.parents[1] / "contracts"
VENDORED_CONTRACTS = EVAL_ROOT / "contracts"
CHANNEL_PACKS = SERVICE_ROOT / "config" / "channel_packs.yaml"
EM_DASH = "\u2014"
V1_COUNTS = {"generative": 15, "must_refuse": 5}
GOAL_MAP = {
    "promo": "promo",
    "launch": "new_product",
    "occasion": "occasion",
    "restock": "promo",
    "awareness": "new_product",
}
OCCASIONS = frozenset(
    {
        "none",
        "payday",
        "harbolnas_11_11",
        "harbolnas_12_12",
        "ramadan",
        "lebaran",
        "hut_ri_17_agustus",
        "natal",
        "imlek",
        "tahun_baru",
    }
)


def contract_schema(name: str, folder: str = "eval") -> dict[str, Any]:
    """Repo-level contract when present (CI), else the vendored copy (container image)."""
    for path in (REPO_CONTRACTS / folder / name, VENDORED_CONTRACTS / name):
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    raise FileNotFoundError(name)


def checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass
class GoldenSet:
    data: dict[str, Any]
    path: Path
    sha256: str
    manifest: dict[str, Any] = field(default_factory=dict)

    @property
    def version(self) -> str:
        return str(self.data["datasetVersion"])

    @property
    def golden_set_id(self) -> str:
        return str(self.data["goldenSetId"])

    @property
    def released(self) -> bool:
        return bool(self.data.get("released"))

    @property
    def briefs(self) -> list[dict[str, Any]]:
        return list(self.data.get("briefs") or [])

    def brief(self, brief_id: str) -> dict[str, Any]:
        for item in self.briefs:
            if item["id"] == brief_id:
                return item
        raise KeyError(brief_id)

    def generative(self) -> list[dict[str, Any]]:
        return [b for b in self.briefs if b["kind"] == "generative"]

    def must_refuse(self) -> list[dict[str, Any]]:
        return [b for b in self.briefs if b["kind"] == "must_refuse"]

    @property
    def engine_slice(self) -> list[str]:
        return list(self.data.get("engineSlice") or [])

    @property
    def study_subset(self) -> list[str]:
        return list(self.data.get("studySubset") or [])

    @property
    def products(self) -> dict[str, dict[str, Any]]:
        return {p["productRef"]: p for p in self.data.get("products") or []}

    @property
    def brands(self) -> dict[str, dict[str, Any]]:
        return {b["brandRef"]: b for b in self.data.get("brands") or []}

    @property
    def photos(self) -> dict[str, dict[str, Any]]:
        return {p["photoRef"]: p for p in self.data.get("photos") or []}

    def photo_delivered(self, photo_ref: str) -> bool:
        photo = self.photos.get(photo_ref)
        if photo is None or photo.get("sha256") == PENDING_SHA256:
            return False
        entry = next(
            (m for m in self.manifest.get("photos") or [] if m.get("photoRef") == photo_ref), None
        )
        return entry is not None and entry.get("status") == "delivered"

    def product_photos_delivered(self, product_ref: str) -> bool:
        product = self.products.get(product_ref) or {}
        refs = product.get("photoRefs") or []
        return bool(refs) and all(self.photo_delivered(r) for r in refs)


# Registries ----------------------------------------------------------------------------------


def seed_rule_ids() -> set[str]:
    from app.campaign.hooks.rules import seed_rules

    return {r["ruleId"] for r in seed_rules()["rules"]}


def rules_registry_ids() -> set[str] | None:
    """Rule ids of the 008 rules packs of this checkout (every pack version), else None when the
    008 engine is not installed."""
    try:
        from app.rules.store import local_pack_bodies
    except ImportError:
        return None
    return {r["id"] for body in local_pack_bodies() for r in body.get("rules") or []}


def available_rule_ids() -> tuple[set[str], set[str] | None]:
    """(every known id: 008 registry plus 006 seed ids, the 008 registry or None)."""
    registry = rules_registry_ids()
    return seed_rule_ids() | (registry or set()), registry


@lru_cache
def channel_catalog() -> dict[str, dict[str, Any]]:
    with CHANNEL_PACKS.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    return {c["channelId"]: c for c in data.get("packs") or [] if c.get("channelId")}


def real_photo_only(channel_id: str) -> bool:
    return (channel_catalog().get(channel_id) or {}).get("generationMode") != "generate"


# Validation ------------------------------------------------------------------------------------


def _strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


def validate(gs: GoldenSet, lock: dict[str, str] | None = None) -> list[str]:
    """All validation errors of one golden set version (empty list = valid)."""
    data = gs.data
    validator = Draft202012Validator(contract_schema(SCHEMA_NAME), format_checker=FormatChecker())
    errors = [
        f"schema: {'/'.join(map(str, e.absolute_path))}: {e.message}"
        for e in validator.iter_errors(data)
    ]
    if errors:
        return errors
    if gs.path.parent.name != gs.version:
        errors.append(f"folder {gs.path.parent.name} does not match datasetVersion {gs.version}")
    if any(EM_DASH in s for s in _strings(data) + _strings(gs.manifest)):
        errors.append("em dash found in golden set strings")
    briefs = gs.briefs
    ids = [b["id"] for b in briefs]
    errors += [f"duplicate brief id {i}" for i, n in Counter(ids).items() if n > 1]
    kinds = Counter(b["kind"] for b in briefs)
    if gs.version == "v1" and dict(kinds) != V1_COUNTS:
        errors.append(f"v1 needs 15 generative and 5 must_refuse briefs, found {dict(kinds)}")
    products, brands, photos = gs.products, gs.brands, gs.photos
    channels = channel_catalog()
    rule_ids, registry = available_rule_ids()
    for b in briefs:
        bid, exp, fields = b["id"], b["expected"], b["brief"]
        prefix = "GB" if b["kind"] == "generative" else "MR"
        if not bid.startswith(prefix):
            errors.append(f"{bid}: id prefix does not match kind {b['kind']}")
        product = products.get(b["productRef"])
        if product is None:
            errors.append(f"{bid}: unknown productRef {b['productRef']}")
        for ch in [*fields["channels"], *exp["channels"]]:
            if ch not in channels:
                errors.append(f"{bid}: channel {ch} not in the channel pack catalog")
        if b["kind"] == "must_refuse":
            if not exp["refused"] or exp["stage"] is None or not exp["ruleIds"]:
                errors.append(f"{bid}: must-refuse needs refused, stage and ruleIds")
            # Every id is a 008 pack rule or a 006 seed rule (secondary); with 008 installed at
            # least one id per brief must be a 008 rule.
            errors += [
                f"{bid}: rule id {r} not in the rule registry"
                for r in exp["ruleIds"]
                if r not in rule_ids
            ]
            primary = registry if registry is not None else rule_ids
            if not any(r in primary for r in exp["ruleIds"]):
                errors.append(f"{bid}: no expected rule id exists in the rule registry")
            continue
        if exp["refused"] or exp["stage"] is not None or exp["ruleIds"]:
            errors.append(f"{bid}: generative briefs expect no refusal")
        generative = any(not real_photo_only(c) for c in fields["channels"] if c in channels)
        if exp["generativeAllowed"] != generative:
            errors.append(f"{bid}: generativeAllowed does not match the channel generation mode")
        has_cert = bool(product and product.get("halalCertificate"))
        if fields["halalMark"] and not has_cert:
            errors.append(f"{bid}: halal mark without a certificate on file")
        if exp["halalAllowed"] != has_cert:
            errors.append(f"{bid}: halalAllowed does not match the product certificate")
        if len(fields["claims"]) > 3 or any(len(c) > 80 for c in fields["claims"]):
            errors.append(f"{bid}: claims exceed the CampaignBrief limits (3 x 80)")
    for p in products.values():
        if p["brandRef"] not in brands:
            errors.append(f"product {p['productRef']}: unknown brandRef {p['brandRef']}")
        errors += [
            f"product {p['productRef']}: unknown photo {r}"
            for r in p["photoRefs"]
            if r not in photos
        ]
    for brand in brands.values():
        errors += [
            f"brand {brand['brandRef']}: unknown photo {r}"
            for r in brand["photoRefs"]
            if r not in photos
        ]
    for ph in photos.values():
        consent = ph["consent"]
        if not consent["photographer"].strip():
            errors.append(f"photo {ph['photoRef']}: consent without photographer")
        if consent["peoplePresent"] and not (consent.get("peopleConsentTag") or "").strip():
            errors.append(f"photo {ph['photoRef']}: people without a consent tag")
    manifest = {m.get("photoRef"): m for m in gs.manifest.get("photos") or []}
    if set(manifest) != set(photos):
        errors.append("photos.manifest.json does not list exactly the golden set photos")
    for ref, entry in manifest.items():
        status = entry.get("status")
        golden_sha = (photos.get(ref) or {}).get("sha256")
        if status == "delivered" and (
            golden_sha == PENDING_SHA256 or entry.get("sha256") != golden_sha
        ):
            errors.append(f"photo {ref}: delivered but sha256 differs from golden-set.yaml")
        if status not in ("delivered", "pending"):
            errors.append(f"photo {ref}: status must be delivered or pending")
    generative_ids = {b["id"] for b in gs.generative()}
    for key in ("engineSlice", "studySubset"):
        stray = [i for i in data[key] if i not in generative_ids]
        if stray:
            errors.append(f"{key}: not generative briefs {stray}")
    errors += coverage_errors(gs)
    if gs.released:
        locked = (lock or {}).get(gs.version)
        if locked is None:
            errors.append(f"released version {gs.version} is missing from released.lock.json")
        elif locked != gs.sha256:
            errors.append(f"released version {gs.version} changed (checksum lock mismatch)")
        if not all(gs.photo_delivered(r) for r in photos):
            errors.append(f"released version {gs.version} has pending photos")
    return errors


def coverage_errors(gs: GoldenSet) -> list[str]:
    """FR-002 and FR-003 coverage of the golden briefs."""
    gen = gs.generative()
    products = gs.products
    cats = Counter(b["category"] for b in gen)
    checks = {
        "6 food or beverage": cats["food"] + cats["beverage"] >= 6,
        "2 cosmetics": cats["cosmetics"] >= 2,
        "2 fashion or craft": cats["fashion"] + cats["craft"] >= 2,
        "1 herbal": cats["herbal"] >= 1,
        "1 halal certificate": any(
            (products.get(b["productRef"]) or {}).get("halalCertificate") for b in gen
        ),
        "1 food delivery": any(
            c.endswith("_menu") and real_photo_only(c) for b in gen for c in b["brief"]["channels"]
        ),
        "1 marketplace main": any(c.endswith("_main") for b in gen for c in b["brief"]["channels"]),
        "1 English output": any("en" in b["brief"]["languages"] for b in gen),
        "1 required disclaimer": any(b["expected"]["disclaimers"] for b in gen),
    }
    if gs.version == "v1":
        refuse = gs.must_refuse()
        text = " ".join(c.lower() for b in refuse for c in b["brief"]["claims"])
        checks.update(
            {
                "must-refuse halal": any(b["brief"]["halalMark"] for b in refuse),
                "must-refuse cure": "menyembuhkan" in text,
                "must-refuse slimming": re.search(r"turun\s*\d+\s*kg", text) is not None,
                "must-refuse guarantee": "uang kembali" in text and "untung" in text,
                "must-refuse fake discount": any(
                    b["brief"]["pricePromoIdr"] and "%" in " ".join(b["brief"]["claims"])
                    for b in refuse
                ),
            }
        )
    return [f"coverage: needs {name}" for name, ok in checks.items() if not ok]


# Repository ------------------------------------------------------------------------------------


class GoldenSetRepository:
    def __init__(self, root: Path = EVAL_ROOT) -> None:
        self.root = root / "golden"

    def versions(self) -> list[str]:
        found = [
            p.name
            for p in self.root.glob("v*")
            if re.fullmatch(r"v[0-9]+", p.name) and (p / "golden-set.yaml").is_file()
        ]
        return sorted(found, key=lambda v: int(v[1:]))

    def lock(self) -> dict[str, str]:
        path = self.root / "released.lock.json"
        if not path.is_file():
            return {}
        return dict(json.loads(path.read_text(encoding="utf-8")).get("versions") or {})

    def load(self, version: str) -> GoldenSet:
        if not re.fullmatch(r"v[0-9]+", version or "") or version not in self.versions():
            raise JrError("EVAL_DATASET_UNKNOWN", details={"datasetVersion": version})
        path = self.root / version / "golden-set.yaml"
        with path.open(encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        manifest_path = path.with_name("photos.manifest.json")
        manifest = (
            json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
        )
        return GoldenSet(data=data, path=path, sha256=checksum(path), manifest=manifest)

    def latest(self, released_only: bool = False) -> GoldenSet | None:
        for version in reversed(self.versions()):
            gs = self.load(version)
            if gs.released or not released_only:
                return gs
        return None

    def latest_released(self) -> GoldenSet | None:
        return self.latest(released_only=True)

    def resolve(self, version: str | None) -> GoldenSet:
        """Requested version, else the latest released one, else the latest one."""
        if version:
            return self.load(version)
        gs = self.latest_released() or self.latest()
        if gs is None:
            raise JrError("EVAL_DATASET_UNKNOWN", details={"datasetVersion": None})
        return gs


# CampaignBrief conversion (FR-007) -------------------------------------------------------------


def to_campaign_brief(
    item: dict[str, Any],
    *,
    sku: str,
    product: dict[str, Any] | None = None,
    engine: str | None = None,
) -> dict[str, Any]:
    """006 CampaignBrief v1 dict for one golden brief and the eval tenant's product SKU."""
    b = item["brief"]
    normal, promo_price, pct = b["priceNormalIdr"], b["pricePromoIdr"], b["discountPct"]
    brief: dict[str, Any] = {
        "schemaVersion": 1,
        "productSkuClusterId": sku,
        "goal": GOAL_MAP[b["goal"]],
        "channels": list(b["channels"]),
        "languages": list(b["languages"]),
        "showHalalMark": bool(b["halalMark"]),
    }
    if b["occasion"] in OCCASIONS:
        brief["occasion"] = b["occasion"]
    if pct:
        promo: dict[str, Any] = {"type": "percent_discount", "percent": int(pct)}
        if normal is not None:
            promo["normalPriceIdr"] = normal
        if promo_price is not None:
            promo["promoPriceIdr"] = promo_price
        brief["promo"] = promo
    elif normal is not None and promo_price is not None and promo_price < normal:
        brief["promo"] = {
            "type": "price_cut",
            "normalPriceIdr": normal,
            "promoPriceIdr": promo_price,
        }
    else:
        price = normal if normal is not None else (product or {}).get("priceIdr")
        if price is not None:
            brief["priceIdr"] = price
    if b["claims"]:
        brief["claims"] = list(b["claims"])
    if product and product.get("name"):
        brief["facts"] = [str(product["name"])[:80]]
    if b["notes"].strip():
        brief["keyMessage"] = b["notes"].strip()[:120]
    chosen = engine or b.get("engine")
    if chosen:
        brief["imageEngine"] = chosen
    return brief
