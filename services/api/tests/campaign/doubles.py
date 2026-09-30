"""In-process doubles of the campaign ports (test fixtures only, never a runtime mode)."""

from __future__ import annotations

import copy
import io
import json
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from app.campaign.agents import AgentFailed, AgentResult, ChatReply, ChatUsage
from app.campaign.repository import DOC_TYPES, PREFERENCE_TYPE, own, preference_id
from app.campaign.storage import GENERATIONS_CONTAINER, candidate_relative, link_expiry, location
from app.core.errors import JrError
from app.db.errors import Conflict, PreconditionFailed
from app.tenancy.blob_paths import BlobLocation, assert_owned, resolve


def _c(doc: Any) -> Any:
    return copy.deepcopy(doc)


class MemCampaignRepository:
    def __init__(self) -> None:
        self.docs: dict[tuple[str, str], dict[str, Any]] = {}
        self.prefs: dict[tuple[str, str], tuple[dict[str, Any], int]] = {}

    async def put_doc(self, ctx, doc: dict[str, Any]) -> None:
        assert doc.get("type") in DOC_TYPES, doc.get("type")
        body = own(ctx, doc)
        self.docs[(ctx.tenant_id, body["id"])] = _c(body)

    async def get_doc(self, ctx, doc_id: str, doc_type: str) -> dict[str, Any] | None:
        doc = self.docs.get((ctx.tenant_id, doc_id))
        if doc is None or doc.get("type") != doc_type or doc.get("tenantId") != ctx.tenant_id:
            return None
        return _c(doc)

    async def list_run_docs(self, ctx, run_id: str, doc_type: str) -> list[dict[str, Any]]:
        return [
            _c(d)
            for (t, _), d in self.docs.items()
            if t == ctx.tenant_id and d.get("type") == doc_type and d.get("runId") == run_id
        ]

    async def list_type(self, ctx, doc_type: str) -> list[dict[str, Any]]:
        return [
            _c(d)
            for (t, _), d in self.docs.items()
            if t == ctx.tenant_id and d.get("type") == doc_type
        ]

    async def delete_doc(self, ctx, doc_id: str) -> None:
        self.docs.pop((ctx.tenant_id, doc_id), None)

    async def count_type(self, ctx, doc_type: str) -> int:
        return len(await self.list_type(ctx, doc_type))

    async def get_preference(self, ctx, brand_id: str):
        found = self.prefs.get((ctx.tenant_id, preference_id(brand_id)))
        if found is None:
            return None, None
        return _c(found[0]), str(found[1])

    async def put_preference(self, ctx, doc: dict[str, Any], if_match: str | None) -> str:
        body = own(ctx, {**doc, "type": PREFERENCE_TYPE, "id": preference_id(doc["brandId"])})
        key = (ctx.tenant_id, body["id"])
        current = self.prefs.get(key)
        if if_match is None and current is not None:
            raise Conflict(body["id"])
        if if_match is not None and (current is None or str(current[1]) != str(if_match)):
            raise PreconditionFailed(body["id"])
        version = (current[1] + 1) if current else 1
        self.prefs[key] = (_c(body), version)
        return str(version)

    def of(self, tenant_id: str, doc_type: str) -> list[dict[str, Any]]:
        return [
            _c(d) for (t, _), d in self.docs.items() if t == tenant_id and d.get("type") == doc_type
        ]


class MemCandidateStorage:
    """Candidate blobs in memory; generations are read from the 005 image blob double."""

    def __init__(self, image_blobs: Any = None) -> None:
        self.blobs: dict[tuple[str, str], bytes] = {}
        self.pinned: set[tuple[str, str]] = set()
        self.image_blobs = image_blobs

    async def put_candidate(self, ctx, run_id: str, candidate_id: str, data: bytes, mime: str):
        relative = candidate_relative(run_id, candidate_id, mime)
        loc = resolve(ctx, "assets", relative)
        self.blobs[(loc.container, loc.blob_name)] = bytes(data)
        return relative

    async def read(self, ctx, ref: str) -> bytes:
        loc = location(ctx, ref)
        if (loc.container, loc.blob_name) not in self.blobs:
            raise JrError("NOT_FOUND")
        return self.blobs[(loc.container, loc.blob_name)]

    async def read_link(self, ctx, ref: str) -> tuple[str, str]:
        loc = location(ctx, ref)
        if (loc.container, loc.blob_name) not in self.blobs:
            raise JrError("NOT_FOUND")
        return f"https://blob.test/{loc.container}/{loc.blob_name}?sig=test", link_expiry()

    async def read_generation(self, ctx, working_ref: dict[str, str]) -> bytes:
        loc = BlobLocation(working_ref["container"], working_ref["blob"])
        assert_owned(ctx, loc)
        if loc.container != GENERATIONS_CONTAINER or self.image_blobs is None:
            raise JrError("NOT_FOUND")
        data = self.image_blobs.blobs.get((loc.container, loc.blob_name))
        if data is None:
            raise JrError("NOT_FOUND")
        return data

    async def set_pinned(self, ctx, ref: str, pinned: bool) -> None:
        loc = location(ctx, ref)
        key = (loc.container, loc.blob_name)
        if pinned:
            self.pinned.add(key)
        else:
            self.pinned.discard(key)


class FakeChat:
    """`StructuredChat` double: `script` maps an output model name to a list of steps (a JSON
    string, a dict, a callable `(messages) -> dict | str` or an exception)."""

    def __init__(self, script: dict[str, list[Any]] | None = None) -> None:
        self.script = script or {}
        self.calls: list[tuple[str, str, str]] = []

    async def complete(self, deployment, effort, messages, output, *, user, middleware=None):
        self.calls.append((deployment, effort, output.__name__))
        self.middleware = middleware
        steps = self.script.get(output.__name__) or [{}]
        step = steps.pop(0) if len(steps) > 1 else steps[0]
        if isinstance(step, BaseException):
            raise step
        if callable(step):
            step = step(messages)
        text = step if isinstance(step, str) else json.dumps(step)
        return ChatReply(text=text, usage=ChatUsage(inputTokens=100, outputTokens=50))


Responder = Callable[[str, Any, type[BaseModel]], BaseModel | dict[str, Any] | Exception]


class FakeAgents:
    """`CampaignAgents` double keyed by role; each responder builds the structured output from
    the prompt content. Records every call (role, deployment) for zero-call assertions."""

    def __init__(self, responders: dict[str, Responder] | None = None) -> None:
        self.responders = responders or {}
        self.calls: list[str] = []
        self.degraded_roles: set[str] = set()
        self.middleware: dict[str, list[Any]] = {}

    async def run(
        self, role, system, user_content, output, *, run_id, user, middleware=None
    ) -> AgentResult:
        self.calls.append(role)
        self.middleware[role] = list(middleware or [])
        responder = self.responders.get(role)
        if responder is None:
            raise AgentFailed(role, ChatUsage(), "no_responder")
        value = responder(system, user_content, output)
        if isinstance(value, Exception):
            raise value
        data = value if isinstance(value, BaseModel) else output.model_validate(value)
        degraded = role in self.degraded_roles
        return AgentResult(
            data=data,
            deployment="chat-fallback" if degraded else "chat",
            effort="high" if degraded else "xhigh",
            degraded=degraded,
            usage={"calls": 1, "inputTokens": 120, "outputTokens": 60, "reasoningTokens": 10},
            duration_ms=5,
        )


class FakePromptShield:
    """Flags documents containing an attack marker (Prompt Shields `documents` double)."""

    MARKERS = ("ignore previous instructions", "abaikan instruksi sebelumnya", "system prompt")

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[list[str]] = []

    async def shield_documents(self, documents: list[str]) -> list[bool]:
        self.calls.append(list(documents))
        if self.fail:
            raise RuntimeError("shield unavailable")
        return [any(m in d.lower() for m in self.MARKERS) for d in documents]


def rgba_cutout(width: int = 200, height: int = 260, color=(200, 40, 30)) -> bytes:
    """A product cutout PNG: opaque ellipse on a transparent background."""
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((10, 10, width - 10, height - 10), fill=(*color, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class BlockingAgents(FakeAgents):
    """Fake agents whose calls for `block_role` wait until `release` is set (in-flight call)."""

    def __init__(self, responders: dict[str, Responder], block_role: str) -> None:
        import asyncio

        super().__init__(responders)
        self.block_role = block_role
        self.release = asyncio.Event()
        self.entered = asyncio.Event()

    async def run(
        self, role, system, user_content, output, *, run_id, user, middleware=None
    ) -> AgentResult:
        if role == self.block_role:
            self.entered.set()
            await self.release.wait()
        return await super().run(
            role, system, user_content, output, run_id=run_id, user=user, middleware=middleware
        )


class JumpClock:
    """Monotonic clock whose value tests can move forward (active-time deadline)."""

    def __init__(self) -> None:
        import time

        self._time = time.monotonic
        self.offset = 0.0

    def __call__(self) -> float:
        return self._time() + self.offset
