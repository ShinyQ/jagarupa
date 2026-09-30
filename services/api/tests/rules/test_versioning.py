"""T039 (US3, FR-005 to FR-008, FR-014): pack versions are immutable and strictly increasing, a
published wording change reaches the next pre-check after the publish sequence poll, a running
run keeps its pinned snapshot, and pack versions travel with pre-check, copy rules and the
Guardian verdict shape."""

from __future__ import annotations

import copy
from datetime import date
from types import SimpleNamespace

from app.campaign.hooks.base import BrandContext
from app.campaign.models import CampaignBrief, CopyPack, CopyVariant, PackVersion
from app.rules.hook_impl import RulesHookImpl
from app.rules.publish import plan_publish, publish
from app.rules.store import PackStore, local_pack_bodies
from tests.rules.doubles import MemPackRepository

CTX = SimpleNamespace(tenant_id="t-umkm-busari")
TODAY = date(2026, 10, 1)


def epi_pack(bodies: list[dict]) -> dict:
    return next(b for b in bodies if b["packId"] == "global/epi-id")


def brand() -> BrandContext:
    return BrandContext(
        brand_id="b-01JAGARUPABRAND0001",
        kit_version=1,
        source="auto_brand_kit",
        register="santai_umkm",
        presets=[],
        category="makanan_olahan",
        product={"skuClusterId": "sku-busarikeripik01", "halal": {"status": "none"}},
        profile={"halalAnswer": "belum"},
    )


def brief(claim: str) -> CampaignBrief:
    return CampaignBrief.model_validate(
        {
            "schemaVersion": 1,
            "productSkuClusterId": "sku-busarikeripik01",
            "goal": "new_product",
            "channels": ["ig_feed_4x5"],
            "languages": ["id"],
            "claims": [claim],
        }
    )


async def test_versions_are_immutable_and_increasing():
    bodies = local_pack_bodies()
    repo = MemPackRepository()
    first = await publish(repo, bodies, published_by="op")
    assert first.ok and len(first.new) == len(bodies) and repo.meta["publishSeq"] == 1
    again = await publish(repo, bodies, published_by="op")
    assert again.ok and not again.new and repo.meta["publishSeq"] == 1
    changed = copy.deepcopy(epi_pack(bodies))
    changed["lexicons"][0]["terms"].append("paling mantap")
    plan = plan_publish([changed], list(repo.docs.values()), published_by="op", publish_seq=2)
    assert plan.errors == ["RULES_PACK_VERSION_EXISTS global/epi-id@1: content differs"]
    v2 = copy.deepcopy(changed)
    v2["version"] = 2
    assert (await publish(repo, [v2], published_by="op")).ok
    older = copy.deepcopy(v2)
    older["version"] = 1
    older["changeNote"] = "late fix"
    plan = plan_publish([v2, older], list(repo.docs.values()), published_by="op", publish_seq=3)
    assert any(e.startswith("RULES_PACK_VERSION_EXISTS global/epi-id@1") for e in plan.errors)
    doc = repo.docs[("_platform", "global~epi-id@2")]
    assert doc["publishedBy"] == "op" and doc["publishSeq"] == 2 and len(doc["fingerprint"]) == 64


async def test_new_version_reaches_precheck_but_not_a_running_run():
    bodies = local_pack_bodies()
    repo = MemPackRepository()
    await publish(repo, bodies, published_by="op")
    clock = SimpleNamespace(now=0.0)
    store = PackStore(repo, clock=lambda: clock.now)
    hook = RulesHookImpl(store)
    hook.today = lambda: TODAY
    b = brand()
    claim = "Rasa paling mantap se-kampung"
    before = await hook.precheck(CTX, brief(claim), b)
    pinned = await hook.resolve(CTX, b, brief(claim))
    running = brand()
    running.rules = pinned

    v2 = copy.deepcopy(epi_pack(bodies))
    v2["version"] = 2
    lexicon = next(lx for lx in v2["lexicons"] if lx["id"] == "superlatives_umkm")
    lexicon["terms"].append("mantap se-kampung")
    await publish(repo, [v2], published_by="op")
    clock.now = 61
    after = await hook.precheck(CTX, brief(claim), b)
    new_hits = [f for f in after if f.ruleId == "EPI-01"]
    assert new_hits and new_hits[0].packVersion == 2
    assert {f.fingerprint for f in after} != {f.fingerprint for f in before}
    fresh = await hook.resolve(CTX, b, brief(claim))
    assert {"packId": "global/epi-id", "version": 2} in fresh.pack_versions
    assert fresh.fingerprint != pinned.fingerprint

    pack = CopyPack(
        id="cc-01JAGARUPACOPY00001",
        runId="r-01JAGARUPARUN00001",
        languages={"id": CopyVariant(headline="Keripik", caption=claim, cta="Pesan")},
    )
    rules = await hook.copy_checks(CTX, pack, brief(claim), running)
    assert {"packId": "global/epi-id", "version": 1} in rules.pack_versions
    assert rules.rules_fingerprint == pinned.fingerprint
    assert rules.document["packVersions"] == pinned.pack_versions
    assert [PackVersion.model_validate(p) for p in rules.pack_versions]
