"""UMKM rubric instantiation (research R7, FR-025 to FR-030).

Pure function of the section 12 template (`config/brand/rubric_templates/umkm-default.v1.yaml`),
the kit profile and the category and channel mappings. No tier field: pass 75 and loop cap 2 come
from the template and are fixed by `rubric.v1`. Rules pack refs stay `resolved: false` until 008.
"""

from __future__ import annotations

import re
from typing import Any

from app.brand.catalogs import BrandCatalogs

ROLE_ORDER = ("primary", "secondary", "accent", "neutral")


def rubric_id(brand_id: str) -> str:
    return f"umkm-{brand_id.lower()}"


def _font(entry: dict[str, Any]) -> str:
    return f"{entry['family']} {entry['weight']}"


def _mentions(term: str, samples: list[str]) -> bool:
    pattern = re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.IGNORECASE)
    return any(pattern.search(s) for s in samples)


def banned_groups(profile: dict[str, Any], catalogs: BrandCatalogs) -> dict[str, Any]:
    template = catalogs.rubric_template
    category = catalogs.category_packs["categories"][profile["category"]]
    groups: dict[str, Any] = {}
    for name, severity in category["banned"].items():
        source = template["banned_groups"][name]
        groups[name] = {"id": list(source["id"]), "en": list(source["en"]), "severity": severity}
    custom = [t for t in profile.get("bannedTerms", {}).get("custom", []) if t.strip()]
    if custom:
        groups["brand_custom"] = {"id": custom, "en": [], "severity": "MAJOR"}
    slop = catalogs.banned_phrases
    voice = list(profile.get("tone", {}).get("voiceSamples", []))
    groups[slop["group"]] = {
        "id": [t for t in slop["id"] if not _mentions(t, voice)],
        "en": [t for t in slop["en"] if not _mentions(t, voice)],
        "severity": slop["severity"],
        "exception": slop["exception"],
    }
    return groups


def instantiate_rubric(
    profile: dict[str, Any],
    catalogs: BrandCatalogs,
    *,
    brand_id: str,
    version: int,
    effective_date: str,
) -> dict[str, Any]:
    template = catalogs.rubric_template
    category = catalogs.category_packs["categories"][profile["category"]]
    gates = [{**gate, "source": "template"} for gate in template["hard_gates"]]
    for gate_id in category["gates"]:
        spec = catalogs.category_packs["gates"][gate_id]
        gates.append(
            {"id": gate_id, "method": spec["method"], "check": spec["check"], "source": "category"}
        )

    palette: dict[str, dict[str, str]] = {}
    for role in ROLE_ORDER:
        entries = {c["key"]: c["hex"] for c in profile["palette"]["colors"] if c["role"] == role}
        if entries:
            palette[role] = entries
    typography = profile["typography"]

    criteria: list[dict[str, Any]] = []
    for item in template["criteria"]:
        criterion: dict[str, Any] = {
            "id": item["id"],
            "weight": item["weight"],
            "method": list(item["method"]),
        }
        placeholders = item.get("placeholders", [])
        if "palette" in placeholders:
            criterion["palette"] = palette
        if "forbidden" in placeholders:
            criterion["forbidden"] = [dict(f) for f in template["forbidden"]]
        if "fonts" in placeholders:
            criterion["fonts"] = {
                "headline": _font(typography["headline"]),
                "body": _font(typography["body"]),
                "legal": _font(typography["legal"]),
            }
        criteria.append(criterion)

    return {
        "id": rubric_id(brand_id),
        "version": f"{version}.0.0",
        "brand": profile["name"],
        "effective_date": effective_date,
        "template": {"id": template["id"], "version": template["version"]},
        "scoring": dict(template["scoring"], scale=dict(template["scoring"]["scale"])),
        "refine": dict(
            template["refine"], feedback_targets=list(template["refine"]["feedback_targets"])
        ),
        "evaluation_order": list(template["evaluation_order"]),
        "hard_gates": gates,
        "criteria": criteria,
        "banned_terms": banned_groups(profile, catalogs),
        "output_schema": dict(template["output_schema"]),
    }


def rules_packs(profile: dict[str, Any], catalogs: BrandCatalogs) -> list[dict[str, Any]]:
    packs: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(pack_id: str, version: int, scope: str, reason: str) -> None:
        if pack_id in seen:
            return
        seen.add(pack_id)
        packs.append(
            {
                "packId": pack_id,
                "version": version,
                "scope": scope,
                "reason": reason,
                "resolved": False,
            }
        )

    for pack in catalogs.category_packs["globalPacks"]:
        add(pack["packId"], pack["version"], "global", pack["reason"])
    category = profile["category"]
    for pack in catalogs.category_packs["categories"][category]["packs"]:
        add(pack["packId"], pack["version"], "category", f"category {category}")
    for channel in profile["channels"]:
        ref = catalogs.channel_packs["channels"][channel]
        add(ref["packId"], ref["version"], "channel", f"channel {channel}")
    return packs


def weights_ok(rubric: dict[str, Any]) -> bool:
    return sum(c["weight"] for c in rubric["criteria"]) == 100


def gate_ids_known(rubric: dict[str, Any], catalogs: BrandCatalogs) -> list[str]:
    known = set(catalogs.rule_ids["rules"])
    return [g["id"] for g in rubric["hard_gates"] if g["id"] not in known]
