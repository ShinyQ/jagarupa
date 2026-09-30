"""015 `RulesHook.scan_text` on the 008 packs: transcript findings with exact offsets, category
from the product when the brand has none, benign text clean, store failure fails closed."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest

from app.core.errors import JrError
from app.rules.hook_impl import RulesHookImpl
from tests.rules.doubles import store_for

CTX = SimpleNamespace(tenant_id="t-umkm-busari")


def hook(store=None) -> RulesHookImpl:
    impl = RulesHookImpl(store or store_for())
    impl.today = lambda: date(2026, 10, 1)
    return impl


async def test_food_claim_in_transcript():
    text = "Halo kak, keripik ini bisa bikin langsing lho, pesan sekarang ya."
    result = await hook().scan_text(CTX, text, None, "makanan_olahan")
    hit = next(f for f in result.findings if f["ruleId"] == "BPOM-FOOD-01")
    start = text.index("bikin langsing")
    assert hit["severity"] == "BLOCKER" and hit["field"] == "transcript"
    assert hit["detector"] == "deterministic" and hit["target"] == "user"
    assert hit["evidence"] == {"quote": "bikin langsing", "start": start, "end": start + 14}
    assert text[hit["evidence"]["start"] : hit["evidence"]["end"]] == "bikin langsing"
    assert {"packId": "reg/bpom-food-id", "version": 1} in result.pack_versions
    assert len(result.fingerprint) == 16


async def test_benign_transcript_is_clean():
    result = await hook().scan_text(
        CTX, "Keripik singkong renyah, isi 250 gram, pedas level 5.", None, "makanan_olahan"
    )
    assert result.findings == []


async def test_store_failure_raises_rules_unavailable():
    store = store_for()
    store.repo.fail = True
    with pytest.raises(JrError) as exc:
        await hook(store).scan_text(CTX, "bikin langsing", None, "makanan_olahan")
    assert exc.value.code == "RULES_UNAVAILABLE"


async def test_voice_screening_uses_the_registered_pack_hook():
    from app.campaign import hooks
    from app.voice.screening import TranscriptScreening
    from tests.conftest import TENANT_A, build_env
    from tests.voice.test_screening import DEMO, ScriptedGate

    env = await build_env()
    hooks.register("rules", hook())
    try:
        record = await TranscriptScreening(ScriptedGate(), 1.0).screen(
            env.ctx(TENANT_A), DEMO, None, "makanan_olahan"
        )
    finally:
        hooks.unregister("rules")
        await env.services.runs.shutdown()
    assert record["decision"] == "allow"
    finding = next(f for f in record["findings"] if f["ruleId"] == "BPOM-FOOD-01")
    ev = finding["evidence"]
    assert DEMO[ev["start"] : ev["end"]] == "bikin langsing"
    assert {"packId": "reg/bpom-food-id", "version": 1} in record["packVersions"]
    assert len(record["rulesFingerprint"]) == 16
