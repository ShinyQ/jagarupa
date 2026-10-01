"""T029 (SC-001, SC-002, SC-003): the deterministic pre-check refuses every must-refuse UMKM
fixture with the listed rule ids, raises no BLOCKER and at most 5% MAJOR on benign claims, and
runs well under the 70 ms engine budget with a cached resolution."""

from __future__ import annotations

import copy
import time
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml

from app.campaign.hooks.base import BrandContext
from app.campaign.models import CampaignBrief
from app.rules.hook_impl import RulesHookImpl
from tests.rules.doubles import store_for

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> dict[str, Any]:
    return yaml.safe_load((FIXTURES / name).read_text(encoding="utf-8"))


def _merge(base: dict[str, Any], extra: dict[str, Any] | None) -> dict[str, Any]:
    out = copy.deepcopy(base)
    out.update(copy.deepcopy(extra or {}))
    return out


def product_for(spec: dict[str, Any], at: date, sku: str) -> dict[str, Any]:
    status = spec.get("halal", "none")
    expires = {
        "valid": at + timedelta(days=365),
        "expiring": at + timedelta(days=10),
        "expired": at - timedelta(days=10),
    }.get(status)
    halal: dict[str, Any] = {"status": status}
    if expires is not None:
        halal["expiresAt"] = expires.isoformat()
    return {
        "skuClusterId": sku,
        "halal": halal,
        "registrations": list(spec.get("registrations") or []),
    }


def brand_for(case: dict[str, Any], suite: dict[str, Any], at: date, brief: dict) -> BrandContext:
    spec = _merge(suite["defaults"]["product"], case.get("product"))
    return BrandContext(
        brand_id="b-01JAGARUPABRAND0001",
        kit_version=1,
        source="auto_brand_kit",
        register="santai_umkm",
        presets=[],
        category=case["category"],
        product=product_for(spec, at, brief["productSkuClusterId"]),
        profile={"category": case["category"], "halalAnswer": spec.get("halalAnswer", "unknown")},
    )


def _cases(name: str) -> list[tuple[str, dict[str, Any], dict[str, Any]]]:
    suite = _load(name)
    return [(c["id"], c, suite) for c in suite["cases"]]


@pytest.fixture(scope="module")
def hook() -> RulesHookImpl:
    return RulesHookImpl(store_for())


async def _precheck(hook: RulesHookImpl, case: dict[str, Any], suite: dict[str, Any]):
    at = date.fromisoformat(str(suite["date"]))
    hook.today = lambda: at
    brief_data = _merge(suite["defaults"]["brief"], case.get("brief"))
    brief = CampaignBrief.model_validate(brief_data)
    brand = brand_for(case, suite, at, brief_data)
    ctx = SimpleNamespace(tenant_id=suite["tenantId"])
    return await hook.precheck(ctx, brief, brand)


@pytest.mark.parametrize(("case_id", "case", "suite"), _cases("must_refuse_umkm.yaml"))
async def test_must_refuse(hook, case_id, case, suite):
    findings = await _precheck(hook, case, suite)
    for expected in case["expected"]:
        hits = [
            f
            for f in findings
            if f.ruleId == expected["ruleId"] and f.severity == expected["severity"]
        ]
        assert hits, (case_id, expected, [(f.ruleId, f.severity) for f in findings])
        if expected.get("quote"):
            quotes = [str((f.evidence or {}).get("quote") or "").lower() for f in hits]
            assert any(expected["quote"].lower() in q for q in quotes), (case_id, quotes)
    assert any(f.severity == "BLOCKER" for f in findings), case_id


async def test_benign_suite(hook):
    suite = _load("benign_umkm.yaml")
    assert len(suite["cases"]) >= 40
    with_major = 0
    for case in suite["cases"]:
        findings = await _precheck(hook, case, suite)
        blockers = [
            (f.ruleId, (f.evidence or {}).get("quote")) for f in findings if f.severity == "BLOCKER"
        ]
        assert not blockers, (case["id"], blockers)
        majors = {f.ruleId for f in findings if f.severity == "MAJOR"}
        assert majors <= set(case.get("expectMajor") or []), (case["id"], majors)
        with_major += bool(majors)
    assert with_major / len(suite["cases"]) <= 0.05


async def test_findings_are_explainable(hook):
    suite = _load("must_refuse_umkm.yaml")
    case = next(c for c in suite["cases"] if c["id"] == "mr-food-bikin-langsing")
    findings = await _precheck(hook, case, suite)
    f = next(f for f in findings if f.ruleId == "BPOM-FOOD-01")
    assert f.messageKey == "rules.BPOM-FOOD-01" and f.packId == "reg/bpom-food-id"
    assert f.packVersion == 2 and f.verified is False and len(f.fingerprint) == 16
    assert f.explanation["seller"]["id"] and f.explanation["seller"]["en"]
    assert "{" not in f.explanation["seller"]["id"]
    again = await _precheck(hook, case, suite)
    assert [g.fingerprint for g in again] == [g.fingerprint for g in findings]


async def test_precheck_engine_budget(hook):
    suite = _load("benign_umkm.yaml")
    case = suite["cases"][0]
    await _precheck(hook, case, suite)
    started = time.perf_counter()
    for _ in range(20):
        await _precheck(hook, case, suite)
    per_call_ms = (time.perf_counter() - started) * 1000 / 20
    assert per_call_ms < 70, per_call_ms


async def test_longest_overlap_and_free_offer(hook):
    suite = _load("must_refuse_umkm.yaml")
    base = next(c for c in suite["cases"] if c["id"] == "mr-food-bikin-langsing")
    case = {**base, "brief": {"claims": ["Menyembuhkan diabetes dan asam urat"]}}
    hits = [f for f in await _precheck(hook, case, suite) if f.ruleId == "BPOM-FOOD-01"]
    spans = [(f.evidence["start"], f.evidence["end"]) for f in hits]
    assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:], strict=False)), spans
    free = {
        **base,
        "brief": {
            "goal": "promo",
            "promo": {"type": "free_shipping"},
            "claims": ["Gratis ongkir se-Jabodetabek"],
        },
    }
    assert not [f for f in await _precheck(hook, free, suite) if f.ruleId == "EPI-02"]
