"""Final gate handoff (T028, FR-036, FR-038): the 007 `composed-asset-input.v1` record per composed
asset. Layout roles map to the 007 vocabulary (`registration` > `other`, `ai_label` >
`disclaimer`); required disclaimers keep their rule ids and exact text."""

from __future__ import annotations

from typing import Any

ROLE_MAP = {"registration": "other", "ai_label": "disclaimer"}
COPY_ROLES = ("headline", "subhead", "price", "cta", "badge", "registration")
INPUT_LAYOUT_KEYS = ("box", "text", "fontPx", "contrast")


def composed_asset_input(
    doc: dict[str, Any],
    *,
    disclaimers: list[dict[str, Any]],
    sku_cluster_id: str | None,
    grade_recipe: dict[str, Any] | None,
) -> dict[str, Any]:
    file = doc.get("file") or {}
    layout = []
    approved: list[dict[str, str]] = []
    for box in doc.get("layout") or []:
        role = ROLE_MAP.get(box["role"], box["role"])
        item = {"role": role, **{k: box[k] for k in INPUT_LAYOUT_KEYS if k in box}}
        layout.append(item)
        if box["role"] in COPY_ROLES and box.get("text"):
            approved.append({"role": ROLE_MAP.get(box["role"], box["role"]), "text": box["text"]})
    required = [
        {"ruleId": b["ruleId"], "text": b["text"]}
        for b in doc.get("layout") or []
        if b["role"] in ("disclaimer", "ai_label") and b.get("ruleId") and b.get("text")
    ]
    for d in disclaimers:
        entry = {"ruleId": d["ruleId"], "text": d["text"]}
        if entry not in required and "caption" not in (d.get("placement") or ""):
            required.append(entry)
    record: dict[str, Any] = {
        "schemaVersion": 1,
        "composedAssetId": doc["id"],
        "candidateId": doc.get("candidateId"),
        "channelId": doc["channelId"],
        "width": file.get("width"),
        "height": file.get("height"),
        "assetRef": file.get("ref"),
        "approvedCopy": approved,
        "requiredDisclaimers": required,
        "layout": layout,
        "postFixesApplied": list(doc.get("postFixesApplied") or []),
    }
    if doc.get("logo"):
        record["logoBox"] = doc["logo"]["box"]
    product = next((b for b in doc.get("layout") or [] if b["role"] == "product"), None)
    lineage = doc.get("lineage") or {}
    if product is not None:
        placement: dict[str, Any] = {"skuClusterId": sku_cluster_id, "box": product["box"]}
        if lineage.get("cutoutIds"):
            placement["cutoutRef"] = f"library/{lineage['cutoutIds'][0]}/cutout"
        record["productPlacements"] = [placement]
    if grade_recipe:
        record["gradeRecipe"] = {
            "presetId": lineage.get("presetId"),
            "lut": grade_recipe.get("base"),
            "saturation": round(float(grade_recipe.get("saturation", 1.0)) - 1.0, 3),
            "grain": float(grade_recipe.get("grainSigma") or 0),
            "vignette": round(float(grade_recipe.get("vignettePct") or 0) / 100, 3),
        }
    if doc.get("safety"):
        record["safety"] = doc["safety"]
    return {k: v for k, v in record.items() if v is not None}
