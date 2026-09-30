"""T015: resolution order, tighten-only extensions, latest effective version, lagging and
unresolved references, rule date status, deterministic fingerprint, 004 placeholders resolved,
store failure and publish polling."""

from __future__ import annotations

import copy
from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest

from app.core.errors import JrError
from app.rules.resolve import ResolveInput, _apply_extension, resolve_rule_set
from app.rules.selection import parse_selection
from app.rules.store import PackStore
from app.rules.validate import validate_packs
from tests.rules.doubles import MemPackRepository, seed, store_for

TENANT = "t-umkm-busari"
AT = date(2026, 10, 1)
SELECTION = parse_selection(
    {
        "version": 1,
        "global": ["global/test-id"],
        "categories": {"makanan_olahan": ["category/food-test"]},
        "channels": {"shopee_main": ["channel/shopee-id"]},
    }
)


def rule(rule_id: str, severity: str = "MINOR", **extra: Any) -> dict[str, Any]:
    body = {
        "id": rule_id,
        "title": {"id": rule_id, "en": rule_id},
        "sourceIds": ["src-house"],
        "severity": severity,
        "checkType": "text",
        "evaluator": "lexicon",
        "params": {"lexiconIds": ["words"], "fields": ["claims"]},
        "explain": {"seller": {"id": "Kata {term} dilarang", "en": "Word {term} is not allowed"}},
        "fixHint": {"id": "Ganti", "en": "Replace"},
        "fix": "rewrite",
        "target": "copywriter",
        "messageKey": f"rules.{rule_id}",
        "verified": False,
        "effectiveFrom": "2026-09-30",
    }
    body.update(extra)
    return body


def pack(pack_id: str, layer: str, version: int = 1, **extra: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "schemaVersion": 1,
        "packId": pack_id,
        "version": version,
        "layer": layer,
        "title": {"id": pack_id, "en": pack_id},
        "verified": False,
        "checked": "2026-09-29",
        "effectiveFrom": "2026-09-30",
        "sources": [{"id": "src-house", "citation": "Test", "status": "house_rule"}],
        "rules": [],
    }
    if layer in ("tenant", "brand"):
        body["binding"] = {"tenantId": TENANT}
    body.update(extra)
    return body


def platform_packs() -> list[dict[str, Any]]:
    return [
        pack(
            "global/test-id",
            "global",
            lexicons=[{"id": "words", "lang": "any", "terms": ["terbaik"]}],
            rules=[
                rule("TST-01"),
                rule("TST-02", "MAJOR", noticeDays=10, effectiveFrom="2026-10-05"),
            ],  # fmt: skip
        ),
        pack(
            "category/food-test",
            "category",
            ruleExtensions=[{"ruleId": "TST-01", "addTerms": ["termurah"]}],
        ),
    ]


def spec(**extra: Any) -> ResolveInput:
    base = {"tenant_id": TENANT, "category": "makanan_olahan", "at": AT}
    base.update(extra)
    return ResolveInput(**base)


async def resolved(bodies: list[dict[str, Any]], **extra: Any):
    store = store_for(bodies)
    await store.ensure_loaded()
    return resolve_rule_set(store, SELECTION, spec(**extra)), store


async def test_layer_order_and_tighten_only_extensions():
    tenant = pack(
        f"tenant/{TENANT}",
        "tenant",
        ruleExtensions=[
            {"ruleId": "TST-01", "raiseSeverityTo": "MAJOR", "addTerms": ["juara"]},
        ],
    )
    rules, _ = await resolved([*platform_packs(), tenant])
    assert [p["packId"] for p in rules.packs] == [
        "global/test-id",
        "category/food-test",
        f"tenant/{TENANT}",
    ]
    tst = rules.rule("TST-01")
    assert tst.severity == "MAJOR" and tst.rule_severity == "MINOR"
    assert tst.extra_terms == ["termurah", "juara"]
    assert tst.extended_by == ["category/food-test@1", f"tenant/{TENANT}@1"]
    assert not rules.warnings


async def test_weakening_is_rejected_and_ignored():
    base = platform_packs()
    base[0]["rules"][0]["severity"] = "MAJOR"
    tenant = pack(
        f"tenant/{TENANT}",
        "tenant",
        ruleExtensions=[{"ruleId": "TST-01", "raiseSeverityTo": "BLOCKER"}],
    )
    weak = copy.deepcopy(tenant)
    weak["ruleExtensions"] = [
        {"ruleId": "TST-01", "widenConditions": {"stages": ["precheck"]}},
    ]
    assert any("RULES_PACK_WEAKENING" in e for e in validate_packs([*base, weak]))
    assert not validate_packs([*base, tenant])
    rules, _ = await resolved(base)
    target = rules.rule("TST-01")
    warnings = _apply_extension(target, {"ruleId": "TST-01", "raiseSeverityTo": "MAJOR",
                                         "widenConditions": {"stages": ["copy"]}},
                                "tenant/x", 1)  # fmt: skip
    assert warnings[0]["code"] == "weakening_ignored" and target.severity == "MAJOR"


async def test_latest_effective_version_and_lagging_reference():
    v2 = copy.deepcopy(platform_packs()[0])
    v2.update(version=2, effectiveFrom="2026-11-01")
    bodies = [*platform_packs(), v2]
    refs = [{"packId": "global/test-id", "version": 1, "scope": "global"}]
    early, _ = await resolved(bodies, brand_refs=refs)
    assert early.packs[0]["version"] == 1 and early.packs[0]["lagging"] is False
    late, _ = await resolved(bodies, brand_refs=refs, at=date(2026, 11, 2))
    assert late.packs[0]["version"] == 2 and late.packs[0]["lagging"] is True
    assert {"code": "reference_lagging", "messageKey": "rules.warnings.reference_lagging",
            "packId": "global/test-id"} in late.warnings  # fmt: skip


async def test_unresolved_channel_and_missing_packs_pass_through():
    refs = [
        {"packId": "channel/tokopedia-id", "version": 1, "scope": "channel"},
        {"packId": "reg/not-published", "version": 1, "scope": "category"},
    ]
    rules, _ = await resolved(platform_packs(), brand_refs=refs, channels=["shopee_main"])
    unresolved = {p["packId"]: p for p in rules.packs if not p["resolved"]}
    assert set(unresolved) == {"channel/tokopedia-id", "channel/shopee-id", "reg/not-published"}
    assert unresolved["channel/tokopedia-id"]["layer"] == "channel"
    assert all(p["reason"] == "pack_unresolved" for p in unresolved.values())
    from app.rules.engine import evaluate_stage

    brief = {"channels": ["shopee_main"], "languages": ["id"], "claims": ["enak"]}
    result = evaluate_stage(rules, "precheck", brief=brief)
    notices = [f for f in result.findings if f["ruleId"] == "RUL-PACK-01"]
    assert len(notices) == 3 and all(f["severity"] == "INFO" for f in notices)


async def test_rule_date_status_and_notice_window():
    rules, _ = await resolved(platform_packs(), at=date(2026, 9, 30))
    assert rules.rule("TST-02").status == "notice"
    rules, _ = await resolved(platform_packs(), at=date(2026, 9, 20))
    assert rules.rule("TST-02").status == "inactive"
    rules, _ = await resolved(platform_packs(), at=date(2026, 10, 5))
    assert rules.rule("TST-02").status == "active"


async def test_fingerprint_is_deterministic():
    a, _ = await resolved(platform_packs())
    b, _ = await resolved(platform_packs())
    c, _ = await resolved(platform_packs(), at=date(2026, 10, 2))
    d, _ = await resolved(platform_packs(), banned_groups={"superlatives": {"id": ["juara"]}})
    assert a.fingerprint == b.fingerprint and len(a.fingerprint) == 16
    assert len({a.fingerprint, c.fingerprint, d.fingerprint}) == 3


async def test_banned_groups_merge_into_lexicons():
    body = platform_packs()
    body[0]["lexicons"].append({"id": "superlatives_umkm", "lang": "any", "terms": ["paling"]})
    rules, _ = await resolved(body, banned_groups={"superlatives": {"id": ["nomor satu"]}})
    assert "nomor satu" in rules.lexicons["superlatives_umkm"]["terms"]


async def test_platform_partition_never_from_a_session():
    store = store_for([*platform_packs(), pack(f"tenant/{TENANT}", "tenant")])
    await store.ensure_loaded()
    assert store.latest(f"tenant/{TENANT}", TENANT) is not None
    assert store.versions(f"tenant/{TENANT}", "_platform") == []
    assert store.versions(f"tenant/{TENANT}", "t-umkm-other") == []
    assert store.tenant_packs("_platform") == []


async def test_store_failure_fails_closed_then_recovers():
    clock = SimpleNamespace(now=0.0)
    repo = MemPackRepository()
    seed(repo, platform_packs())
    repo.fail = True
    store = PackStore(repo, clock=lambda: clock.now)
    with pytest.raises(JrError) as exc:
        await store.ensure_loaded()
    assert exc.value.code == "RULES_UNAVAILABLE"
    repo.fail = False
    with pytest.raises(JrError):
        await store.ensure_loaded()
    clock.now = 61
    await store.ensure_loaded()
    assert store.latest_version("global/test-id") == 1


async def test_publish_seq_change_is_picked_up():
    clock = SimpleNamespace(now=0.0)
    repo = MemPackRepository()
    seed(repo, platform_packs())
    store = PackStore(repo, clock=lambda: clock.now)
    await store.ensure_loaded()
    v2 = copy.deepcopy(platform_packs()[0])
    v2["version"] = 2
    seed(repo, [v2])
    await store.ensure_loaded()
    assert store.latest_version("global/test-id") == 1
    clock.now = 60
    await store.ensure_loaded()
    assert store.latest_version("global/test-id") == 2


def test_brand_resolve_reports_resolved_versions():
    from app.brand.service import BrandService

    service = BrandService.__new__(BrandService)
    service.pack_lookup = lambda pack_id, tenant: {"global/uupk-id": 1}.get(pack_id)
    refs = [
        {"packId": "global/uupk-id", "version": 1, "scope": "global", "resolved": False},
        {"packId": "channel/shopee-id", "version": 1, "scope": "channel", "resolved": False},
    ]
    out = service._resolve_pack_refs(refs, TENANT)
    assert out[0]["resolved"] is True and out[0]["version"] == 1
    assert out[1]["resolved"] is False
    assert refs[0]["resolved"] is False


async def test_real_packs_resolve_for_every_004_category():
    store = store_for()
    await store.ensure_loaded()
    from app.rules.selection import load_selection

    selection = load_selection()
    for category in selection.categories:
        rules = resolve_rule_set(store, selection, spec(category=category))
        assert all(p["resolved"] for p in rules.packs), category
        assert rules.summary["ruleCount"]["total"] > 0
