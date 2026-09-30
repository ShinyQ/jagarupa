"""Stage and condition applicability, criterion rows and weight renormalization (T014, FR-032,
FR-049, research R2).

Criteria, checks and gates declare stages and conditions as data; this module filters them for
one evaluation. Brand rubric criteria are mapped to stages by `criteriaStages` in the gate catalog
(unknown ids default to final only) and to evidence by `guardian_criteria.yaml`. Weights are
renormalized to 100 over the criteria that apply and have evidence.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from app.guardian.definition import CONFIG, read_yaml
from app.guardian.models import GateCatalog, SlopCheck, SlopDefinition

CRITERIA_FILE = CONFIG / "guardian_criteria.yaml"
CONDITIONS = (
    "product_present",
    "people_present",
    "copy_present",
    "layout_present",
    "generative_channel",
)


@dataclass(frozen=True)
class CriterionDef:
    criterion_id: str
    rubric: str  # "brand" | "slop"
    weight: int
    checks: tuple[str, ...]
    vision: bool
    rules: bool = False


@dataclass
class CriteriaMap:
    brand: dict[str, dict[str, Any]] = field(default_factory=dict)
    severity_scores: dict[str, float] = field(default_factory=dict)


@lru_cache
def load_criteria_map() -> CriteriaMap:
    data = read_yaml(CRITERIA_FILE)
    return CriteriaMap(
        brand=dict(data.get("brand") or {}),
        severity_scores={str(k): float(v) for k, v in (data.get("severity_scores") or {}).items()},
    )


def conditions_met(required: list[str] | None, present: set[str]) -> bool:
    return all(c in present for c in required or [])


def applicable_checks(defn: SlopDefinition, stage: str, present: set[str]) -> list[SlopCheck]:
    return [
        c
        for c in defn.checks
        if c.applies is not False and stage in c.stages and conditions_met(c.conditions, present)
    ]


def slop_criteria(defn: SlopDefinition, stage: str) -> list[CriterionDef]:
    return [
        CriterionDef(c.id, "slop", c.weight, tuple(c.checks), "vision" in c.method)
        for c in defn.criteria
        if stage in c.stages
    ]


def brand_stages(catalog: GateCatalog, criterion_id: str) -> list[str]:
    return list(catalog.criteriaStages.get(criterion_id) or ["final"])


def brand_criteria(
    rubric: dict[str, Any], catalog: GateCatalog, stage: str, cmap: CriteriaMap | None = None
) -> list[CriterionDef]:
    """Rubric criteria applicable at `stage`. Criteria unknown to the evidence map are scored by
    the vision judge when their rubric method includes vision."""
    cmap = cmap or load_criteria_map()
    out: list[CriterionDef] = []
    for item in rubric.get("criteria") or []:
        cid = str(item.get("id") or "")
        if not cid or stage not in brand_stages(catalog, cid):
            continue
        spec = cmap.brand.get(cid)
        methods = list(item.get("method") or [])
        if spec is None:
            if "vision" not in methods:
                continue
            spec = {"checks": [], "vision": True}
        out.append(
            CriterionDef(
                cid,
                "brand",
                int(item.get("weight") or 0),
                tuple(spec.get("checks") or ()),
                bool(spec.get("vision")) and "vision" in methods,
                bool(spec.get("rules")),
            )
        )
    return out


def renormalize(weights: dict[str, int]) -> dict[str, float]:
    """Weights rescaled to sum 100 over the applicable criteria (empty when none apply)."""
    total = sum(w for w in weights.values() if w > 0)
    if total <= 0:
        return {}
    return {k: w * 100.0 / total for k, w in weights.items() if w > 0}
