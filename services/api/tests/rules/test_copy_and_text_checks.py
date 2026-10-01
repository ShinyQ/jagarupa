"""T044: copy checks with the LLM pass (stubbed only at the chat client boundary) and OCR text
checks: MAJOR cap, verbatim drop, unknown ids, skip on BLOCKER, unavailable path with
`RUL-LLM-01`, usage entry, UL-01 channel exclusion and exact strings, registration text and
disclaimer verification at the final gate, generation constraints and the Slop pack provider."""

from __future__ import annotations

import json
from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest

from app.campaign.agents import ChatReply, ChatUsage
from app.campaign.hooks.base import BrandContext
from app.campaign.models import CampaignBrief, CopyPack, CopyVariant
from app.core.config import Settings
from app.rules.hook_impl import RulesHookImpl
from app.rules.llm import RulesJudge
from app.rules.slop import PackSlopDefinitionProvider
from tests.rules.doubles import store_for

CTX = SimpleNamespace(tenant_id="t-umkm-busari", user_id="u-demo")
TODAY = date(2026, 10, 1)


class FakeChat:
    """StructuredChat transport double: scripted replies or exceptions per call."""

    def __init__(self, *replies: Any) -> None:
        self.replies = list(replies)
        self.calls: list[tuple[str, str, list[dict[str, Any]]]] = []

    async def complete(self, deployment, effort, messages, output, *, user, middleware=None):
        self.calls.append((deployment, effort, messages))
        reply = self.replies.pop(0) if self.replies else TimeoutError()
        if isinstance(reply, BaseException):
            raise reply
        return ChatReply(text=json.dumps(reply), usage=ChatUsage(1, 100, 20, 5))


class Usage:
    def __init__(self) -> None:
        self.entries: list[dict[str, Any]] = []

    async def add(self, ctx, entry):
        self.entries.append(entry)


def brand(**extra: Any) -> BrandContext:
    base = dict(
        brand_id="b-01JAGARUPABRAND0001",
        kit_version=1,
        source="auto_brand_kit",
        register="santai_umkm",
        presets=[],
        category="makanan_olahan",
        product={
            "skuClusterId": "sku-busarikeripik01",
            "halal": {"status": "valid", "expiresAt": "2027-12-31"},
            "registrations": [{"type": "PIRT", "number": "206320101234567"}],
        },
        profile={"halalAnswer": "sudah_halal"},
    )
    base.update(extra)
    return BrandContext(**base)


def brief(**extra: Any) -> CampaignBrief:
    body = {
        "schemaVersion": 1,
        "productSkuClusterId": "sku-busarikeripik01",
        "goal": "promo",
        "promo": {"type": "price_cut", "normalPriceIdr": 25000, "promoPriceIdr": 20000},
        "channels": ["ig_feed_4x5"],
        "languages": ["id"],
        "facts": ["pedas level 5", "isi 250 gram"],
    }
    body.update(extra)
    return CampaignBrief.model_validate(body)


def copy(caption: str, headline: str = "Keripik pedas Bu Sari") -> CopyPack:
    return CopyPack(
        id="cc-01JAGARUPACOPY00001",
        runId="r-01JAGARUPARUN00001",
        languages={"id": CopyVariant(headline=headline, caption=caption, cta="Pesan sekarang")},
    )


@pytest.fixture(scope="module")
def store():
    return store_for()


def hook_with(store, chat: FakeChat | None, usage: Usage | None = None) -> RulesHookImpl:
    judge = RulesJudge.from_chat(chat, Settings(_env_file=None), usage) if chat else None
    hook = RulesHookImpl(store, judge=judge)
    hook.today = lambda: TODAY
    return hook


CAPTION = "Keripik pedas level 5, isi 250 gram, sekarang cuma 5 ribu saja kak."


async def test_llm_finding_is_capped_verbatim_and_filtered(store):
    chat = FakeChat(
        {
            "findings": [
                {"ruleId": "UUPK-01", "field": "copy.id.caption", "quote": "cuma 5 ribu saja",
                 "rationale": "price differs from the promo", "confidence": "high"},
                {"ruleId": "UUPK-01", "field": "copy.id.caption", "quote": "gratis sebulan",
                 "rationale": "not in the text", "confidence": "low"},
                {"ruleId": "XYZ-01", "field": "copy.id.caption", "quote": "Keripik",
                 "rationale": "unknown rule", "confidence": "low"},
            ]
        }
    )  # fmt: skip
    usage = Usage()
    b = brand(run_id="r-01JAGARUPARUN00001")
    rules = await hook_with(store, chat, usage).copy_checks(CTX, copy(CAPTION), brief(), b)
    llm = [f for f in rules.rule_findings if f["detector"] == "llm"]
    assert [(f["ruleId"], f["severity"], f["ruleSeverity"]) for f in llm] == [
        ("UUPK-01", "MAJOR", "BLOCKER")
    ]
    start = CAPTION.index("cuma 5 ribu saja")
    assert llm[0]["evidence"] == {"quote": "cuma 5 ribu saja", "start": start, "end": start + 16}
    assert rules.document["llm"] == {"status": "ran", "deployment": "chat", "droppedFindings": 2}
    result = next(r for r in rules.rule_results if r["ruleId"] == "UUPK-01")
    assert result == {"ruleId": "UUPK-01", "status": "fail"}
    assert not [f for f in rules.rule_findings if f["ruleId"] == "RUL-LLM-01"]
    assert chat.calls[0][0] == "chat" and chat.calls[0][1] == "xhigh"
    prompt = chat.calls[0][2][1]["content"]
    assert "<<<COPY_DATA" in prompt[1]["text"] and CAPTION in prompt[1]["text"]
    assert "UUPK-01" in prompt[0]["text"] and CAPTION not in prompt[0]["text"]
    assert usage.entries and usage.entries[0]["role"] == "rules"
    assert usage.entries[0]["runId"] == "r-01JAGARUPARUN00001"


async def test_llm_skipped_on_deterministic_blocker(store):
    chat = FakeChat({"findings": []})
    rules = await hook_with(store, chat).copy_checks(
        CTX, copy("Keripik ini bikin langsing kak"), brief(), brand()
    )
    assert rules.document["llm"] == {"status": "skipped_blocker"}
    assert chat.calls == []
    assert any(f["ruleId"] == "BPOM-FOOD-01" for f in rules.rule_findings)


async def test_llm_unavailable_after_fallback(store):
    chat = FakeChat(TimeoutError(), TimeoutError())
    rules = await hook_with(store, chat).copy_checks(CTX, copy(CAPTION), brief(), brand())
    assert [c[0] for c in chat.calls] == ["chat", "chat-fallback"]
    assert chat.calls[1][1] == "high"
    assert rules.document["llm"] == {"status": "unavailable"}
    notice = [f for f in rules.rule_findings if f["ruleId"] == "RUL-LLM-01"]
    assert notice and notice[0]["severity"] == "INFO"
    # uupk-id@2 (016): UUPK-01 keeps its deterministic lexicon result; the unavailable LLM pass
    # is reported by the RUL-LLM-01 notice above.
    result = next(r for r in rules.rule_results if r["ruleId"] == "UUPK-01")
    assert result["status"] == "pass"
    assert all(f.severity != "INFO" for f in rules.findings)


async def test_llm_fallback_deployment_is_reported(store):
    chat = FakeChat(TimeoutError(), {"findings": []})
    rules = await hook_with(store, chat).copy_checks(CTX, copy(CAPTION), brief(), brand())
    assert rules.document["llm"] == {"status": "ran", "deployment": "chat-fallback"}
    result = next(r for r in rules.rule_results if r["ruleId"] == "UUPK-01")
    assert result == {"ruleId": "UUPK-01", "status": "pass"}


async def test_ul01_exact_strings_and_marketplace_exclusion(store):
    hook = hook_with(store, None)
    both = await hook.copy_checks(
        CTX, None, brief(channels=["ig_feed_4x5", "shopee_main"], languages=["id", "en"]), brand()
    )
    assert [(d["lang"], d["text"], d.get("supplement")) for d in both.required_disclaimers] == [
        ("id", "Dibuat dengan AI", None),
        ("en", "Made with AI", True),
    ]
    assert both.required_disclaimers[0]["channels"] == ["ig_feed_4x5"]
    marketplace = await hook.copy_checks(CTX, None, brief(channels=["shopee_main"]), brand())
    assert marketplace.required_disclaimers == []
    assert not [d for d in marketplace.directives if d["type"] == "ai_label"]


async def test_final_gate_verifies_disclaimer_and_registration_text(store):
    hook = hook_with(store, None)
    b = brief(showRegistration="PIRT")
    good = await hook.text_checks(
        CTX, {"ocr": "Keripik Bu Sari\nP-IRT No.\n206320101234567 Dibuat  dengan AI"}, b, brand(),
        "final",
    )  # fmt: skip
    ids = {f["ruleId"] for f in good.rule_findings if f["severity"] != "INFO"}
    assert "AI-01" not in ids and "BPOM-FOOD-03" not in ids
    bad = await hook.text_checks(
        CTX, {"ocr": "Keripik Bu Sari P-IRT No. 206320101239999 Dibuat oleh AI"}, b, brand(),
        "final",
    )  # fmt: skip
    ids = {f["ruleId"] for f in bad.rule_findings}
    assert {"AI-01", "BPOM-FOOD-03"} <= ids
    results = {r["ruleId"]: r["status"] for r in bad.rule_results}
    assert results["AI-01"] == "fail" and results["BPOM-FOOD-03"] == "fail"
    assert results["HAL-02"] == "delegated" and results["MKT-ALL-04"] == "delegated"
    loop = await hook.text_checks(CTX, {"ocr": "PALING ENAK se-Indonesia"}, b, brand(), "in_loop")
    assert any(f["ruleId"] == "EPI-01" for f in loop.rule_findings)
    assert loop.document["llm"] == {"status": "skipped_stage"}


async def test_vision_rules_and_generation_constraints(store):
    hook = hook_with(store, None)
    final = await hook.vision_rules(CTX, brand(), brief(), "final")
    assert {"HAL-01", "HAL-02", "EPI-03", "EPI-04"} <= {v["ruleId"] for v in final}
    hal01 = next(v for v in final if v["ruleId"] == "HAL-01")
    assert hal01["referenceAsset"] == "halal_mark_official"
    constraints = await hook.generation_constraints(CTX, brand(), brief())
    assert any("halal" in c["text"] for c in constraints)


def test_normalize_constraints_adds_rule_constraints():
    from app.campaign.shot_spec import FIXED_CONSTRAINTS, normalize_constraints

    out = normalize_constraints({"constraints": ["soft light"]}, ["no halal logo"])
    assert out["constraints"] == [*FIXED_CONSTRAINTS, "no halal logo", "soft light"]
    assert normalize_constraints({"constraints": []})["constraints"] == list(FIXED_CONSTRAINTS)


async def test_slop_provider_from_pack_with_file_fallback(store):
    await store.ensure_loaded()
    provider = PackSlopDefinitionProvider(store)
    assert provider.version == 1
    assert provider.get()["id"] == "slop-detector"
    offline = PackSlopDefinitionProvider(store_for([]))
    assert offline.get()["id"] == "slop-detector"


class FakeGuidance:
    status, mode, playbookVersion, droppedForSafety = "ok", "minimal", "pb-20260930-0a1b2c3d", 0

    def citations_for(self, rule_id: str) -> list[dict[str, Any]]:
        return [
            {
                "refId": "1",
                "sourceFile": "umkm/promo-dan-harga.md",
                "section": f"Superlatif [{rule_id}]",
                "ruleIds": [rule_id],
                "excerpt": "Hindari kata paling tanpa bukti.",
                "playbookVersion": self.playbookVersion,
            }
        ]


class FakePlaybook:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[list[str]] = []

    async def guidance_for_findings(self, ctx, findings, stage):
        self.calls.append([f["ruleId"] for f in findings])
        if self.fail:
            raise TimeoutError
        return FakeGuidance()


async def test_playbook_guidance_attaches_and_feeds_the_rewrite(store):
    from app.campaign.executors.copywriter import passages_part, rule_fixes

    playbook = FakePlaybook()
    hook = RulesHookImpl(store, playbook=playbook)
    hook.today = lambda: TODAY
    rules = await hook.copy_checks(CTX, copy("Keripik paling renyah kak"), brief(), brand())
    epi = next(f for f in rules.rule_findings if f["ruleId"] == "EPI-01")
    assert epi["severity"] == "MINOR" and epi["playbookCitations"][0]["ruleIds"] == ["EPI-01"]
    assert rules.document["playbook"] == {
        "status": "ok",
        "mode": "minimal",
        "citationCount": 1,
        "playbookVersion": "pb-20260930-0a1b2c3d",
    }
    fixes, passages = rule_fixes(rules)
    assert fixes[0]["ruleId"] == "EPI-01" and fixes[0]["quote"].lower() == "paling"
    part = passages_part(passages)["text"]
    assert part.startswith("<documents>") and "Hindari kata paling" in part
    degraded = RulesHookImpl(store, playbook=FakePlaybook(fail=True))
    degraded.today = lambda: TODAY
    again = await degraded.copy_checks(CTX, copy("Keripik paling renyah kak"), brief(), brand())
    assert again.document["playbook"]["status"] == "degraded"
    assert [f["severity"] for f in again.rule_findings if f["ruleId"] == "EPI-01"] == ["MINOR"]
