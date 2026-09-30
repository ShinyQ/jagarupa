"""T044 (SC-012, FR-044): every gate id of the UMKM rubric (004 template hard gates plus the
category gates) that is a rules pack rule gets a rule result from the rules hook at the Guardian
stages, so no gate is `not_evaluated` because a rules evaluator is missing. Gates owned by 007
(product, safety, AI text) and 009 (channel) are not rules pack rules."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from app.campaign.hooks.base import BrandContext
from app.campaign.models import CampaignBrief
from app.rules.evaluators.registry import REGISTRY
from app.rules.hook_impl import RulesHookImpl
from app.rules.store import local_pack_bodies
from tests.rules.doubles import store_for

CONFIG = Path(__file__).resolve().parents[2] / "config" / "brand"
TEMPLATE = yaml.safe_load((CONFIG / "rubric_templates" / "umkm-default.v1.yaml").read_text())
MAPPING = yaml.safe_load((CONFIG / "category_packs.yaml").read_text())
PACK_RULES = {r["id"]: r for b in local_pack_bodies() for r in b["rules"]}
OK = {"pass", "fail", "delegated", "not_applicable"}


def gate_ids(category: str) -> list[str]:
    gates = [g["id"] for g in TEMPLATE["hard_gates"]]
    return list(dict.fromkeys([*gates, *MAPPING["categories"][category]["gates"]]))


def test_pack_rules_have_evaluators():
    assert {r["evaluator"] for r in PACK_RULES.values()} <= set(REGISTRY)


@pytest.mark.parametrize("category", sorted(MAPPING["categories"]))
async def test_rubric_gates_are_evaluated(category):
    hook = RulesHookImpl(store_for())
    brand = BrandContext(
        brand_id="b-01JAGARUPABRAND0001",
        kit_version=1,
        source="auto_brand_kit",
        register="santai_umkm",
        presets=[],
        category=category,
        product={"skuClusterId": "sku-busarikeripik01", "halal": {"status": "none"}},
        profile={"halalAnswer": "belum"},
    )
    brief = CampaignBrief.model_validate(
        {
            "schemaVersion": 1,
            "productSkuClusterId": "sku-busarikeripik01",
            "goal": "new_product",
            "channels": ["ig_feed_4x5"],
            "languages": ["id"],
        }
    )
    ctx = SimpleNamespace(tenant_id="t-umkm-busari")
    wanted = [g for g in gate_ids(category) if g in PACK_RULES]
    assert "HAL-01" in wanted
    for stage in ("in_loop", "final"):
        result = await hook.text_checks(ctx, {"ocr": "Keripik renyah"}, brief, brand, stage)
        statuses = {r["ruleId"]: r for r in result.rule_results}
        for gate in wanted:
            assert gate in statuses, (category, stage, gate)
            assert statuses[gate]["status"] in OK, (category, stage, statuses[gate])
