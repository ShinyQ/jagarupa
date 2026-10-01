"""Vision judge prompts (T033, T038, T042, research R8).

One combined structured-output call per stage covers the applicable brand and slop vision
criteria. The stable prefix (instruction, catalog of criteria and allowed rule ids per brand and
stage) comes first so the model service can cache it; the variable part carries the code metrics
summary, OCR boxes, shot spec and images. The final judge gets a distinct, independent instruction
and never sees first-pass scores. Prompts are data for the model only: nothing here reaches users.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from app.guardian.models import SlopCheck

FIRST_PASS_INSTRUCTION = (
    "You are the Brand Guardian first-pass reviewer for Indonesian UMKM campaign images. "
    "Score each listed criterion 0 to 5 using its scoring guide and report findings only for the "
    "listed rule ids, each with a tight normalized region [x, y, w, h] (use [0, 0, 0, 0] when the "
    "issue has no region), a short evidence summary in Bahasa Indonesia, the allowed fix route and "
    "the shot spec fields to change for regenerate findings. Code metrics are measured facts: do "
    "not contradict them and do not report code-decided rule ids. The product was pasted from the "
    "seller's real photo; judge whether the scene around it is believable. Return JSON only."
)
FINAL_INSTRUCTION = (
    "You are an independent final reviewer for Indonesian UMKM campaign images. Another reviewer "
    "may have looked at this image; you do not know their opinion. Judge from scratch with the "
    "same criteria and rule ids, be strict on anatomy, product count and AI artifacts, and follow "
    "the same output rules: regions normalized [x, y, w, h] or [0, 0, 0, 0], short Bahasa "
    "Indonesia evidence, only allowed fix routes, no code-decided rule ids. Return JSON only."
)
OCR_FALLBACK = (
    "Text recognition is unavailable: also list every piece of visible text in visibleText with "
    "its region. Otherwise leave visibleText empty."
)


@dataclass
class RuleSpec:
    rule_id: str
    check: str
    severity: str
    fixes: list[str]
    threshold: str | None = None


@dataclass
class CriterionSpec:
    criterion_id: str
    rubric: str
    guide: dict[str, str] = field(default_factory=dict)


@dataclass
class JudgeRequest:
    stage: str
    criteria: list[CriterionSpec]
    rules: list[RuleSpec]
    metrics: dict[str, dict[str, float]]
    ocr_boxes: list[dict[str, Any]]
    shot_spec: dict[str, Any] | None
    copy_texts: list[str]
    image: bytes
    cutout: bytes | None = None
    product_crop: bytes | None = None
    people_crops: list[bytes] = field(default_factory=list)
    ocr_unavailable: bool = False
    code_decided: set[str] = field(default_factory=set)
    # 008 pack vision rules by rule id (severity, messageKey, verified stay server side).
    pack_rules: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def allowed(self) -> dict[str, set[str]]:
        return {r.rule_id: set(r.fixes) for r in self.rules}

    @property
    def criterion_keys(self) -> set[tuple[str, str]]:
        return {(c.rubric, c.criterion_id) for c in self.criteria}


def vision_rules(
    checks: list[SlopCheck], thresholds: dict[str, dict[str, float]]
) -> list[RuleSpec]:
    out = []
    for check in checks:
        if check.method not in ("vision", "text") or check.id == "SLP-T05":
            continue
        if check.method == "text" and check.id != "SLP-T07":
            continue
        minimum = (thresholds.get(check.id) or {}).get("scoreMin") or (
            thresholds.get(check.id) or {}
        ).get("naturalMin")
        out.append(
            RuleSpec(
                check.id,
                check.check,
                check.severity,
                [check.fix],
                f"report when below {int(minimum)}/5" if minimum else None,
            )
        )
    return out


def catalog_text(req: JudgeRequest) -> str:
    catalog = {
        "stage": req.stage,
        "criteria": [
            {"criterionId": c.criterion_id, "rubric": c.rubric, "scoringGuide": c.guide}
            for c in req.criteria
        ],
        "rules": [
            {
                "ruleId": r.rule_id,
                "check": r.check,
                "severity": r.severity,
                "allowedFix": r.fixes,
                **({"threshold": r.threshold} if r.threshold else {}),
            }
            for r in req.rules
        ],
    }
    return json.dumps(catalog, ensure_ascii=False, separators=(",", ":"))


def context_text(req: JudgeRequest) -> str:
    context: dict[str, Any] = {
        "codeMetrics": req.metrics,
        "codeDecidedRuleIds": sorted(req.code_decided),
        "ocrWords": req.ocr_boxes[:40],
    }
    if req.shot_spec:
        context["shotSpec"] = {
            k: req.shot_spec.get(k)
            for k in ("intendedUse", "composition", "scene", "subject", "people", "props")
            if req.shot_spec.get(k) is not None
        }
    if req.copy_texts:
        context["approvedCopy"] = req.copy_texts[:8]
    return json.dumps(context, ensure_ascii=False, separators=(",", ":"), default=str)


def build_messages(req: JudgeRequest, final: bool) -> tuple[str, list[dict[str, Any]]]:
    from app.campaign.agents import image_part, text_part

    system = (FINAL_INSTRUCTION if final else FIRST_PASS_INSTRUCTION) + "\n\nCatalog:\n"
    system += catalog_text(req)
    if req.ocr_unavailable:
        system += "\n\n" + OCR_FALLBACK
    parts: list[dict[str, Any]] = [text_part("Context:\n" + context_text(req))]
    parts.append(text_part("Image under review:"))
    parts.append(image_part(req.image))
    if req.cutout is not None and req.product_crop is not None:
        parts.append(text_part("Original product photo and the product as it appears:"))
        parts.append(image_part(req.cutout, "image/png"))
        parts.append(image_part(req.product_crop, "image/png"))
    if req.people_crops:
        parts.append(text_part("Close-ups of faces and hands (presence only, no identity):"))
        parts.extend(image_part(crop) for crop in req.people_crops[:4])
    return system, parts
