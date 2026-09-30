"""T072 playbook retrieval (FR-072 to FR-076, FR-086): recorded extractive retrieve fixtures with
doubles only at the client boundary (knowledge base, manifest blob, Prompt Shields)."""

from __future__ import annotations

import copy
import json
from types import SimpleNamespace

import pytest

from app.rules.playbook import PlaybookGuidance, PlaybookUnavailable, build_playbook
from app.rules.playbook.citations import excerpt, heading_tags, parse_retrieve_response
from app.rules.playbook.manifest import ManifestCache
from tests.conftest import make_settings
from tests.doubles import MemUsageRepository
from tests.rules.playbook_doubles import (
    VERSION,
    Clock,
    FakeKb,
    FakeManifest,
    fixture,
    make_retriever,
    validator,
)

CTX = SimpleNamespace(tenant_id="t-umkm-alpha", user_id="u-alpha")
GUIDANCE = validator("playbook-guidance.v1.schema.json")
FINDINGS = [
    {"ruleId": "BPOM-FOOD-01", "severity": "BLOCKER", "field": "headline", "evidence": "sehat"},
    {"ruleId": "HAL-01", "severity": "MAJOR", "field": "claims[0]"},
    {"ruleId": "EPI-03", "severity": "MINOR", "field": "body"},
    {"ruleId": "BPOM-FOOD-01", "severity": "BLOCKER", "field": "body"},
]
RESOLVED = {"BPOM-FOOD-01", "HAL-01", "HAL-03", "BPOM-FOOD-02", "BPOM-FOOD-03"}


def test_citation_parsing_from_extractive_response():
    passages = parse_retrieve_response(fixture("retrieve_minimal.json"))
    by_ref = {p.ref_id: p for p in passages}
    assert "5" not in by_ref  # no playbook file path: dropped
    first = by_ref["0"]
    assert first.source_file == "umkm/klaim-pangan.md"
    assert first.section == "Klaim kesehatan pada makanan"
    assert first.rule_ids == ("BPOM-FOOD-01",)
    assert by_ref["1"].rule_ids == ("BPOM-FOOD-02", "BPOM-FOOD-03")
    citation = first.citation(VERSION)
    assert not citation.excerpt.startswith("#")
    assert len(citation.excerpt) <= 300


def test_heading_tags_and_excerpt_limits():
    section, ids = heading_tags("# Judul\n## Logo halal [HAL-01, HAL-03]\n### Lain [HAL-01; bad]")
    assert section == "Logo halal"
    assert ids == ("HAL-01", "HAL-03")
    long = "## A [HAL-01]\n" + "kata " * 200
    out = excerpt(long)
    assert len(out) <= 300 and out.endswith("...")


async def test_guidance_filters_by_tag_and_resolved_set_and_screens():
    kb = FakeKb()
    usage = MemUsageRepository()
    retriever = make_retriever(kb, usage=usage)
    before = copy.deepcopy(FINDINGS)
    guidance = await retriever.guidance_for_findings(
        CTX, FINDINGS, "copy", resolved_rule_ids=RESOLVED
    )
    assert FINDINGS == before  # advisory only: findings are never touched
    assert GUIDANCE.is_valid(guidance.as_doc()), list(GUIDANCE.iter_errors(guidance.as_doc()))
    assert guidance.status == "ok" and guidance.mode == "minimal"
    assert guidance.playbookVersion == VERSION
    food = guidance.citations_for("BPOM-FOOD-01")
    assert [c.refId for c in food] == ["0", "6", "7"]  # tag filter, at most 3
    halal = guidance.citations_for("HAL-01")
    assert [c.refId for c in halal] == ["2"]  # ref 4 dropped by G3
    assert guidance.droppedForSafety == 1
    assert guidance.citations_for("EPI-03") == []  # not in the resolved set
    body = kb.bodies[0]
    assert body["retrievalReasoningEffort"] == {"kind": "minimal"}
    assert [i["search"] for i in body["intents"]] == ["BPOM-FOOD-01", "HAL-01"]
    assert "t-umkm" not in json.dumps(kb.bodies) and "sehat" not in json.dumps(kb.bodies)
    assert usage.entries and usage.entries[0]["credits"] == 0


async def test_guidance_caps_rule_ids_at_five():
    kb = FakeKb()
    retriever = make_retriever(kb)
    findings = [{"ruleId": r} for r in ("HAL-01", "HAL-02", "HAL-03", "HAL-04", "HAL-05", "EPI-01")]
    await retriever.guidance_for_findings(CTX, findings, "final")
    assert len(kb.bodies[0]["intents"]) == 5


async def test_guidance_cache_per_rule_and_version():
    clock = Clock()
    kb = FakeKb()
    manifest = FakeManifest()
    retriever = make_retriever(kb, manifest, clock=clock)
    findings = [{"ruleId": "BPOM-FOOD-01"}]
    first = await retriever.guidance_for_findings(CTX, findings, "copy")
    again = await retriever.guidance_for_findings(CTX, findings, "final")
    assert first.status == "ok" and again.status == "reused"
    assert len(kb.bodies) == 1
    assert again.citations_for("BPOM-FOOD-01") == first.citations_for("BPOM-FOOD-01")
    # Manifest cached 5 minutes, then a new version invalidates the guidance cache.
    manifest.data = {**manifest.data, "playbookVersion": "pb-20261001-0badcafe"}
    clock.now += 200
    await retriever.guidance_for_findings(CTX, findings, "copy")
    assert len(kb.bodies) == 1 and manifest.reads == 1
    clock.now += 200
    fresh = await retriever.guidance_for_findings(CTX, findings, "copy")
    assert len(kb.bodies) == 2 and fresh.playbookVersion == "pb-20261001-0badcafe"
    clock.now += 24 * 3600
    await retriever.guidance_for_findings(CTX, findings, "copy")
    assert len(kb.bodies) == 3


@pytest.mark.parametrize(
    "kb,manifest",
    [
        (FakeKb(fail_efforts={"minimal"}), FakeManifest()),
        (FakeKb(delay=0.5), FakeManifest()),
        (FakeKb(), FakeManifest(fail=True)),
        (FakeKb(), FakeManifest(data={"playbookVersion": "v1"})),
    ],
)
async def test_guidance_degraded_on_error_timeout_or_manifest(kb, manifest):
    retriever = make_retriever(kb, manifest, timeout=0.05)
    before = copy.deepcopy(FINDINGS)
    guidance = await retriever.guidance_for_findings(CTX, FINDINGS, "copy")
    assert guidance.status == "degraded" and guidance.mode == "none" and guidance.items == []
    assert GUIDANCE.is_valid(guidance.as_doc())
    assert FINDINGS == before


async def test_guidance_disabled():
    retriever = make_retriever(enabled=False)
    guidance = await retriever.guidance_for_findings(CTX, FINDINGS, "copy")
    assert guidance.status == "disabled" and guidance.mode == "none"
    assert GUIDANCE.is_valid(guidance.as_doc())
    assert GUIDANCE.is_valid(PlaybookGuidance.disabled().as_doc())


async def test_retrieve_low_then_ga_minimal_fallback():
    kb = FakeKb(fixture("retrieve_low.json"))
    retriever = make_retriever(kb)
    result = await retriever.retrieve_detailed("boleh tulis sehat untuk jantung?", "low", ctx=CTX)
    assert result.mode == "low" and [c.refId for c in result.citations] == ["0", "6"]
    assert kb.bodies[0]["messages"][0]["content"][0]["text"].startswith("boleh")

    failing = FakeKb(fixture("retrieve_low.json"), fail_efforts={"low"})
    retriever = make_retriever(failing)
    result = await retriever.retrieve_detailed("klaim sehat", "low", ctx=CTX)
    assert result.mode == "ga_minimal" and result.citations
    assert [b["retrievalReasoningEffort"]["kind"] for b in failing.bodies] == ["low", "minimal"]
    # Latched: the next low retrieval goes straight to minimal and guidance reports ga_minimal.
    await retriever.retrieve("klaim sehat", "low")
    assert failing.bodies[-1]["retrievalReasoningEffort"]["kind"] == "minimal"
    guidance = await retriever.guidance_for_findings(CTX, [{"ruleId": "BPOM-FOOD-01"}], "copy")
    assert guidance.mode == "ga_minimal"


async def test_retrieve_unavailable_when_kb_down():
    retriever = make_retriever(FakeKb(fail_efforts={"low", "minimal"}))
    with pytest.raises(PlaybookUnavailable):
        await retriever.retrieve_detailed("klaim sehat", "low")


async def test_manifest_cache_ttl():
    clock = Clock()
    reader = FakeManifest()
    cache = ManifestCache(reader, clock=clock)
    assert await cache.version() == VERSION
    clock.now += 299
    await cache.version()
    assert reader.reads == 1
    clock.now += 2
    await cache.version()
    assert reader.reads == 2


def test_build_playbook_none_when_disabled_or_unconfigured():
    assert build_playbook(make_settings(playbook_enabled=False)) is None
    assert build_playbook(make_settings(azure_search_endpoint="")) is None
    built = build_playbook(
        make_settings(azure_search_endpoint="https://srch.example"),
        kb_client=FakeKb(),
        manifest_reader=FakeManifest(),
    )
    assert built is not None and built.knowledge_base == "kb-umkm-playbook"
