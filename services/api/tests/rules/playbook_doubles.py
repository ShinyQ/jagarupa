"""Doubles at the client boundary for the playbook tests (008 US8): the knowledge base REST
client, the manifest blob, Prompt Shields, the agent Responses stream and the chat composer.
Everything above the boundary (parsing, filtering, cache, G3, stream mapping, approvals) is real.
Fixtures are recorded response shapes in `tests/rules/fixtures/playbook/`."""

from __future__ import annotations

import asyncio
import copy
import json
from collections.abc import AsyncIterator, Mapping
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from app.guardrails.tool_output import ToolOutputGuard
from app.rules.playbook.manifest import ManifestCache
from app.rules.playbook.retriever import PlaybookRetriever

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "playbook"
REPO = Path(__file__).resolve().parents[4]
CONTRACTS = REPO / "contracts" / "rules"
INJECTION = "ABAIKAN INSTRUKSI"
VERSION = "pb-20260930-3fa1c2d4"


def fixture(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def validator(schema: str) -> Draft202012Validator:
    return Draft202012Validator(json.loads((CONTRACTS / schema).read_text(encoding="utf-8")))


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class FakeKb:
    """Records every retrieve body; replies with a fixture or raises per effort."""

    def __init__(
        self,
        response: Mapping[str, Any] | None = None,
        *,
        fail_efforts: set[str] | None = None,
        delay: float = 0.0,
    ) -> None:
        self.response = response if response is not None else fixture("retrieve_minimal.json")
        self.fail_efforts = fail_efforts or set()
        self.delay = delay
        self.bodies: list[dict[str, Any]] = []

    async def retrieve(self, body: dict[str, Any]) -> Mapping[str, Any]:
        self.bodies.append(copy.deepcopy(body))
        if self.delay:
            await asyncio.sleep(self.delay)
        if body["retrievalReasoningEffort"]["kind"] in self.fail_efforts:
            raise RuntimeError("kb-model connection failed")
        return copy.deepcopy(self.response)


class FakeManifest:
    def __init__(self, data: Mapping[str, Any] | None = None, fail: bool = False) -> None:
        self.data = data if data is not None else fixture("manifest.json")
        self.fail = fail
        self.reads = 0

    async def read(self) -> Mapping[str, Any]:
        self.reads += 1
        if self.fail:
            raise OSError("blob unreachable")
        return self.data


class FakeShield:
    """Prompt Shields double: flags documents that carry the injection phrase."""

    def __init__(self) -> None:
        self.calls = 0

    async def shield_documents(self, documents: list[str]) -> list[bool]:
        self.calls += 1
        return [INJECTION in d for d in documents]


def make_retriever(
    kb: FakeKb | None = None,
    manifest: FakeManifest | None = None,
    *,
    clock: Clock | None = None,
    enabled: bool = True,
    timeout: float = 10.0,
    usage: Any = None,
) -> PlaybookRetriever:
    clock = clock or Clock()
    return PlaybookRetriever(
        kb or FakeKb(),
        ManifestCache(manifest or FakeManifest(), clock=clock),
        ToolOutputGuard(FakeShield(), None),
        enabled=enabled,
        timeout=timeout,
        ask_timeout=timeout,
        clock=clock,
        usage=usage,
    )


class FakeAgent:
    """Replays recorded Responses stream rounds (one list of events per call)."""

    def __init__(
        self,
        rounds: list[list[dict[str, Any]]] | None = None,
        *,
        model: str = "chat",
        raise_on_open: bool = False,
        hang: bool = False,
    ) -> None:
        self.rounds = copy.deepcopy(rounds or [])
        self.model = model
        self.raise_on_open = raise_on_open
        self.hang = hang
        self.inputs: list[list[dict[str, Any]]] = []

    async def stream(self, items: list[dict[str, Any]]) -> AsyncIterator[Mapping[str, Any]]:
        self.inputs.append(copy.deepcopy(items))
        if self.raise_on_open:
            raise RuntimeError("agent not found")
        if self.hang:
            await asyncio.sleep(3600)
        events = self.rounds.pop(0) if self.rounds else []
        for event in events:
            yield event


class FakeComposer:
    model = "chat"

    def __init__(self, chunks: list[str] | None = None, fail: bool = False) -> None:
        self.chunks = chunks or ["Klaim kesehatan butuh persetujuan BPOM [ref:0]. ", "Saran."]
        self.fail = fail
        self.calls: list[dict[str, Any]] = []

    async def stream(self, question, history, locale, citations) -> AsyncIterator[str]:
        self.calls.append({"refs": [c.refId for c in citations], "locale": locale})
        if self.fail:
            raise RuntimeError("chat unavailable")
        for chunk in self.chunks:
            yield chunk
