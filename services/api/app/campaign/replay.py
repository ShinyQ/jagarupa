"""Pinned campaign replays (T072, FR-067, FR-068, research R13).

Pin copies the source run's recorded events (type, data and millisecond offsets from the run start)
and its result into `campaign_replay` documents in `jr/runs` without TTL, chunked at 200 events.
Candidate blobs referenced by the replay get a `pinned` marker so lifecycle cleanup keeps them.
At most 5 replays per tenant; only the tenant owner pins and unpins; demo sessions are refused.
The `campaign_replay` run kind plays the events back with timing compressed to at most 90 s.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import TYPE_CHECKING, Any

from app.campaign.models import CampaignReplayChunk, new_id
from app.core.errors import JrError
from app.core.ids import iso

if TYPE_CHECKING:
    from app.campaign.deps import CampaignDeps
    from app.tenancy.context import TenantContext

DOC_TYPE = "campaign_replay"
PIN_LIMIT = 5
CHUNK_EVENTS = 200
MAX_REPLAY_MS = 90_000
# Lifecycle events are emitted by the replay run itself (001 RunService), never copied.
LIFECYCLE_EVENTS = frozenset(
    {
        "run.accepted",
        "run.started",
        "run.succeeded",
        "run.failed",
        "run.cancelled",
        "status.waiting_quota",
    }
)


def _ms(ts: str) -> float:
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp() * 1000.0


def scale_for(total_ms: int) -> float:
    """Factor applied to recorded offsets so the replay lasts at most 90 s."""
    return 1.0 if total_ms <= MAX_REPLAY_MS else MAX_REPLAY_MS / float(total_ms)


def duration_s(total_ms: int) -> int:
    return max(1, min(90, math.ceil(total_ms * scale_for(total_ms) / 1000.0)))


def chunk_id(replay_id: str, chunk: int) -> str:
    return replay_id if chunk == 0 else f"{replay_id}.{chunk}"


def view(head: dict[str, Any]) -> dict[str, Any]:
    return {
        "replayId": head["replayId"],
        "sourceRunId": head["sourceRunId"],
        "label": head.get("label") or "",
        "pinnedAt": head["pinnedAt"],
        "durationS": int(head.get("durationS") or 1),
    }


def _require_owner(ctx: TenantContext) -> None:
    if ctx.demo:
        raise JrError("DEMO_READ_ONLY")
    if "owner" not in ctx.roles:
        raise JrError("ROLE_FORBIDDEN", details={"required": ["owner"]})


async def heads(deps: CampaignDeps, ctx: TenantContext) -> list[dict[str, Any]]:
    docs = await deps.repo.list_type(ctx, DOC_TYPE)
    out = [d for d in docs if int(d.get("chunk", 0)) == 0 and d.get("tenantId") == ctx.tenant_id]
    out.sort(key=lambda d: d.get("pinnedAt", ""), reverse=True)
    return out


async def list_replays(deps: CampaignDeps, ctx: TenantContext) -> dict[str, Any]:
    return {"items": [view(h) for h in await heads(deps, ctx)], "limit": PIN_LIMIT}


async def get_head(deps: CampaignDeps, ctx: TenantContext, replay_id: str) -> dict[str, Any]:
    head = await deps.repo.get_doc(ctx, chunk_id(replay_id, 0), DOC_TYPE)
    if head is None or head.get("replayId") != replay_id:
        raise JrError("NOT_FOUND")
    return head


async def load_events(
    deps: CampaignDeps, ctx: TenantContext, head: dict[str, Any]
) -> list[dict[str, Any]]:
    events = list(head.get("events") or [])
    for chunk in range(1, int(head.get("chunks") or 1)):
        doc = await deps.repo.get_doc(ctx, chunk_id(head["replayId"], chunk), DOC_TYPE)
        if doc is not None:
            events.extend(doc.get("events") or [])
    return events


async def source_result(
    deps: CampaignDeps, ctx: TenantContext, run_id: str, events: list[dict[str, Any]]
) -> dict[str, Any] | None:
    for event in reversed(events):
        if event["type"] == "run.succeeded" and isinstance(event["data"].get("result"), dict):
            return dict(event["data"]["result"])
    docs = await deps.repo.list_run_docs(ctx, run_id, "campaign_result")
    if docs:
        doc = docs[0]
        return {k: v for k, v in doc.items() if k not in ("id", "type", "tenantId", "runId")}
    return None


async def _label(deps: CampaignDeps, ctx: TenantContext, run: Any, label: str | None) -> str:
    if label and label.strip():
        return label.strip()[:80]
    sku = (run.input or {}).get("productSkuClusterId")
    if sku and deps.library is not None:
        found = await deps.library.repo.get_cluster(ctx, sku)
        if found is not None and found[0].tenantId == ctx.tenant_id:
            return found[0].name[:80]
    return run.id


async def pin(
    deps: CampaignDeps, ctx: TenantContext, run_id: str, label: str | None = None
) -> dict[str, Any]:
    _require_owner(ctx)
    run = await deps.runs.get(ctx, run_id)
    if run.kind != "campaign":
        raise JrError("REPLAY_SOURCE_INVALID", details={"state": run.kind})
    if run.state != "succeeded":
        raise JrError("REPLAY_SOURCE_INVALID", details={"state": run.state})
    existing = await heads(deps, ctx)
    if any(h.get("sourceRunId") == run_id for h in existing):
        raise JrError("REPLAY_SOURCE_INVALID", details={"state": "pinned"})
    if len(existing) >= PIN_LIMIT:
        raise JrError("REPLAY_PIN_LIMIT", details={"limit": PIN_LIMIT})
    envelopes = await deps.events.replay(run_id, 0)
    if not envelopes:
        raise JrError("REPLAY_SOURCE_INVALID", details={"state": "events_expired"})
    started = next((e for e in envelopes if e["type"] == "run.started"), envelopes[0])
    start_ms = _ms(started["ts"])
    recorded = [
        {
            "offsetMs": max(0, int(round(_ms(e["ts"]) - start_ms))),
            "type": e["type"],
            "data": e["data"],
        }
        for e in envelopes
        if e["type"] not in LIFECYCLE_EVENTS
    ]
    total_ms = max((e["offsetMs"] for e in recorded), default=0)
    result = await source_result(deps, ctx, run_id, envelopes)
    candidates = await deps.repo.list_run_docs(ctx, run_id, "campaign_candidate")
    refs = [c["workingRef"] for c in candidates if c.get("workingRef")]
    replay_id = new_id("replay")
    pinned_at = iso()
    label_text = await _label(deps, ctx, run, label)
    chunks = [recorded[i : i + CHUNK_EVENTS] for i in range(0, len(recorded), CHUNK_EVENTS)] or [[]]
    for index, events in enumerate(chunks):
        # Validate the stored shape against the frozen replay contract.
        CampaignReplayChunk.model_validate(
            {
                "schemaVersion": 1,
                "replayId": replay_id,
                "sourceRunId": run_id,
                "label": label_text,
                "chunk": index,
                "events": events,
            }
        )
    for ref in refs:
        await deps.storage.set_pinned(ctx, ref, True)
    head: dict[str, Any] = {}
    for index, events in reversed(list(enumerate(chunks))):
        doc: dict[str, Any] = {
            "id": chunk_id(replay_id, index),
            "type": DOC_TYPE,
            "schemaVersion": 1,
            "replayId": replay_id,
            "sourceRunId": run_id,
            "label": label_text,
            "chunk": index,
            "events": events,
        }
        if index == 0:
            campaign = getattr(run, "campaign", None) or {}
            doc.update(
                {
                    "chunks": len(chunks),
                    "pinnedBy": ctx.user_id,
                    "pinnedAt": pinned_at,
                    "sourceDurationMs": total_ms,
                    "durationS": duration_s(total_ms),
                    "result": result,
                    "candidateRefs": refs,
                    "brief": dict(run.input or {}),
                    "profile": campaign.get("profile"),
                }
            )
            head = doc
        # Chunk 0 is written last: a replay is listed only once all its chunks exist.
        await deps.repo.put_doc(ctx, doc)
    await deps.audit.record(
        ctx,
        "campaign.replay_pinned",
        target=f"replay:{replay_id}",
        after={"sourceRunId": run_id, "events": len(recorded), "chunks": len(chunks)},
    )
    return view(head)


async def unpin(deps: CampaignDeps, ctx: TenantContext, replay_id: str) -> None:
    _require_owner(ctx)
    head = await get_head(deps, ctx, replay_id)
    await deps.repo.delete_doc(ctx, chunk_id(replay_id, 0))
    for chunk in range(1, int(head.get("chunks") or 1)):
        await deps.repo.delete_doc(ctx, chunk_id(replay_id, chunk))
    still = {ref for h in await heads(deps, ctx) for ref in h.get("candidateRefs") or []}
    for ref in head.get("candidateRefs") or []:
        if ref not in still:
            await deps.storage.set_pinned(ctx, ref, False)
    await deps.audit.record(
        ctx,
        "campaign.replay_unpinned",
        target=f"replay:{replay_id}",
        before={"sourceRunId": head["sourceRunId"]},
    )
