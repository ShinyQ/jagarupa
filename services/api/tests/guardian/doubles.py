"""In-process doubles for the Guardian tests (no Azure, no runtime mock mode)."""

from __future__ import annotations

import json
from typing import Any

from app.campaign.agents import ChatReply, ChatUsage
from app.core.errors import JrError
from app.db.errors import Conflict, PreconditionFailed
from app.guardian.evidence import location
from app.guardian.repository import FINGERPRINT_TYPE, VERDICT_TYPE, fingerprint_id, own
from app.tenancy.blob_paths import resolve


class MemGuardianRepository:
    def __init__(self) -> None:
        self.docs: dict[tuple[str, str], dict[str, Any]] = {}
        self.fps: dict[tuple[str, str], tuple[dict[str, Any], str]] = {}
        self._etag = 0

    async def create_verdict(self, ctx, doc: dict[str, Any]) -> dict[str, Any]:
        body = own(ctx, {**doc, "type": VERDICT_TYPE})
        key = (ctx.tenant_id, body["id"])
        if key in self.docs:
            return self.docs[key]
        self.docs[key] = json.loads(json.dumps(body, default=str))
        return self.docs[key]

    async def get_verdict(self, ctx, doc_id: str) -> dict[str, Any] | None:
        return self.docs.get((ctx.tenant_id, doc_id))

    async def list_run_verdicts(self, ctx, run_id: str) -> list[dict[str, Any]]:
        return [
            d for (t, _), d in self.docs.items() if t == ctx.tenant_id and d.get("runId") == run_id
        ]

    async def get_fingerprints(self, ctx, brand_id: str):
        found = self.fps.get((ctx.tenant_id, fingerprint_id(brand_id)))
        return (found[0], found[1]) if found else (None, None)

    async def put_fingerprints(self, ctx, doc: dict[str, Any], if_match: str | None) -> str:
        key = (ctx.tenant_id, doc["id"])
        current = self.fps.get(key)
        if if_match is None and current is not None:
            raise Conflict("exists")
        if if_match is not None and (current is None or current[1] != if_match):
            raise PreconditionFailed("etag")
        self._etag += 1
        etag = f"e{self._etag}"
        self.fps[key] = (own(ctx, {**doc, "type": FINGERPRINT_TYPE}), etag)
        return etag


class MemEvidenceStore:
    def __init__(self, candidates: Any = None) -> None:
        self.blobs: dict[tuple[str, str], bytes] = {}
        self.candidates = candidates
        self.sources: list[Any] = []

    async def put(self, ctx, ref: str, data: bytes, mime: str) -> None:
        loc = location(ctx, ref)
        self.blobs[(loc.container, loc.blob_name)] = bytes(data)

    async def read_link(self, ctx, ref: str) -> tuple[str, str]:
        loc = location(ctx, ref)
        if (loc.container, loc.blob_name) not in self.blobs:
            raise JrError("GUARDIAN_EVIDENCE_NOT_FOUND")
        return f"https://blob.test/{loc.container}/{loc.blob_name}?sig=test", "2026-10-12T03:30:00Z"

    async def read_asset(self, ctx, ref: str) -> bytes:
        loc = resolve(ctx, "assets", ref)
        key = (loc.container, loc.blob_name)
        if key in self.blobs:
            return self.blobs[key]
        for source in (self.candidates, *self.sources):
            if source is not None and key in source.blobs:
                return source.blobs[key]
        raise JrError("NOT_FOUND")

    def put_asset(self, ctx, ref: str, data: bytes) -> None:
        loc = resolve(ctx, "assets", ref)
        self.blobs[(loc.container, loc.blob_name)] = data


class FakeRead:
    def __init__(self, words: list[Any] | None = None, fail: bool = False) -> None:
        self.words = words or []
        self.fail = fail
        self.calls = 0

    async def read(self, image: bytes):
        self.calls += 1
        if self.fail:
            raise RuntimeError("read down")
        return list(self.words)


class FakeEmbed:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    async def embed(self, image: bytes):
        import numpy as np

        if self.fail:
            raise RuntimeError("embed down")
        vec = np.zeros(1024, dtype=np.float32)
        vec[0] = 1.0
        return vec


def judgment(
    criteria: dict[tuple[str, str], int] | None = None,
    findings: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "criteria": [
            {"criterionId": cid, "rubric": rubric, "score": score, "note": ""}
            for (rubric, cid), score in (criteria or {}).items()
        ],
        "findings": [
            {
                "ruleId": f["ruleId"],
                "severity": f.get("severity", "MAJOR"),
                "region": f.get("region", [0, 0, 0, 0]),
                "evidence": f.get("evidence", ""),
                "fix": f.get("fix", "regenerate"),
                "fixHint": f.get("fixHint", ""),
                "shotSpecFields": f.get("shotSpecFields", []),
            }
            for f in findings or []
        ],
        "visibleText": [],
    }


class FakeJudgeChat:
    """`StructuredChat` double: returns the scripted judgment per deployment and records calls
    (deployment, effort) for model policy assertions."""

    def __init__(self, by_deployment: dict[str, dict[str, Any] | Exception] | None = None) -> None:
        self.by_deployment = by_deployment or {}
        self.calls: list[tuple[str, str]] = []
        self.prompts: list[str] = []

    async def complete(self, deployment, effort, messages, output, *, user, middleware=None):
        self.calls.append((deployment, effort))
        self.prompts.append(json.dumps(messages, default=str, ensure_ascii=False))
        scripted = self.by_deployment.get(deployment, judgment())
        if isinstance(scripted, Exception):
            raise scripted
        return ChatReply(
            text=json.dumps(scripted), usage=ChatUsage(calls=1, inputTokens=100, outputTokens=50)
        )
