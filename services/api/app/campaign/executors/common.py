"""Shared helpers of the campaign executors: step events, guarded execution, agent calls with
usage and spans, image renders with per-candidate content-filter accounting, composite-back and
candidate storage."""

from __future__ import annotations

import asyncio
import io
import json
import logging
from collections.abc import Awaitable
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel

from app.campaign.agents import AgentFailed, AgentResult, text_part, text_usage_entry
from app.campaign.events import CampaignEmitter, ProgressEvent
from app.campaign.executors.state import CampaignState, StepFailed
from app.campaign.models import Candidate, CompositeRecord, new_id
from app.campaign.telemetry import campaign_span, record_agent, set_span_attrs
from app.core.errors import JrError
from app.runs.kinds.base import RunCancelled, RunFailed

if TYPE_CHECKING:
    from agent_framework import WorkflowContext

    from app.images.capabilities import ImageOp, ImageResult

logger = logging.getLogger(__name__)


async def out(wctx: WorkflowContext, state: CampaignState, event: ProgressEvent) -> None:
    """Yield one frozen event through the workflow (mapped to the run's event writer)."""
    await wctx.yield_output(event)


async def step(
    wctx: WorkflowContext, state: CampaignState, agent: str, status: str, **kwargs: Any
) -> None:
    await out(wctx, state, CampaignEmitter.agent_step_event(agent, status, **kwargs))


async def guard(state: CampaignState, node: str, coro: Awaitable[Any], **span_attrs: Any) -> Any:
    """Run one executor body; failures become one coded run failure, cancel a stop flag."""
    if state.stopped():
        close = getattr(coro, "close", None)
        if close is not None:
            close()
        return None
    try:
        with campaign_span(node, state.ctx, run_id=state.run_id, **span_attrs):
            return await coro
    except StepFailed as exc:
        state.fail(exc.code, exc.reason, exc.state)
    except RunCancelled:
        state.stop = state.stop or "cancelled"
    except RunFailed as exc:
        state.fail(exc.code or "INTERNAL_ERROR", exc.reason, exc.state)
    except JrError as exc:
        state.fail(exc.code, "kind_failed")
    except Exception:  # noqa: BLE001 - mapped to one terminal failure code
        logger.exception("campaign step %s failed", node)
        state.fail("INTERNAL_ERROR", "system_failure")
    return None


def json_part(payload: dict[str, Any]) -> dict[str, Any]:
    return text_part(json.dumps(payload, ensure_ascii=False, default=str))


async def call_agent(
    state: CampaignState,
    role: str,
    system: str,
    content: list[dict[str, Any]],
    output: type[BaseModel],
) -> AgentResult:
    """Structured agent call with a `jr.campaign.agent.<role>` span and a `text_usage` entry."""
    deps = state.deps
    with campaign_span(f"agent.{role}", state.ctx, run_id=state.run_id) as current:
        try:
            result = await deps.agents.run(
                role,
                system,
                content,
                output,
                run_id=state.run_id,
                user=state.ctx.user_id or "",
                middleware=[tool_guard(state, role)],
            )
        except AgentFailed as failed:
            await _usage(state, role, failed)
            raise
        record_agent(current, result, tenant_id=state.ctx.tenant_id)
    state.record_agent(role, result)
    await _usage(state, role, result)
    return result


def tool_guard(state: CampaignState, role: str) -> Any:
    """G3 function middleware with the role's tool allowlist (FR-049); refuses any tool outside
    it and screens tool results. Without a configured guard every tool is still refused."""
    from app.campaign.agents import tool_allowlist
    from app.guardrails.tool_output import ToolOutputGuard

    guard = state.deps.g3 or ToolOutputGuard(None, None)
    return guard.function_middleware(
        tool_allowlist(role), ctx=state.ctx, run_id=state.run_id, emit=state.run.emit
    )


async def _usage(state: CampaignState, role: str, result: AgentResult | AgentFailed) -> None:
    if state.deps.usage is None:
        return
    try:
        await state.deps.usage.add(state.ctx, text_usage_entry(state.run_id, role, result))
    except Exception:  # noqa: BLE001 - usage entries never fail the run
        logger.warning("text usage entry failed for run %s", state.run_id)


# Images --------------------------------------------------------------------------------------


class RenderOutcome:
    def __init__(
        self,
        result: ImageResult | None,
        data: bytes | None,
        *,
        blocked: bool = False,
        code: str | None = None,
        retried: bool = False,
    ) -> None:
        self.result = result
        self.data = data
        self.blocked = blocked
        self.code = code
        self.retried = retried


async def render(state: CampaignState, op: ImageOp) -> RenderOutcome:
    """One `ImageService.render` call on its own `RenderRun` (so one candidate's content-filter
    retry never affects another). Accounting is aggregated on the state."""
    from app.images.service import RenderRun

    deps = state.deps
    assert deps.images is not None and state.run.image is not None
    base = _base_price(state)
    reserved_image = max(0, state.run.reserved - base)
    key = f"quota:{id(op)}"

    async def emit(event_type: str, data: dict[str, Any]) -> Any:
        # Waiting for engine quota (005 limiter) is not active processing time (FR-017).
        if event_type == "status.waiting_quota":
            state.pause(key)
        else:
            state.resume(key)
        return await state.run.emit(event_type, data)

    rr = RenderRun(
        run_id=state.run_id,
        emit=emit,
        cancelled=lambda: state.stopped(),
        image=state.run.image,
        reserved_image_credits=reserved_image,
    )
    try:
        result = await deps.images.render(state.ctx, rr, op)
    except RunFailed as exc:
        if exc.state == "blocked":
            return RenderOutcome(None, None, blocked=True, code="NO_CANDIDATES", retried=True)
        return RenderOutcome(None, None, code=exc.code or "IMAGE_ENGINE_ERROR")
    finally:
        # Also on RunCancelled and asyncio.CancelledError (draft deadline, cancel grace): every
        # completed image operation is settled.
        state.resume(key)
        _account(state, rr)
    if state.stopped():
        # Cancelled while in flight: the call is settled, its output discarded (edge case).
        return RenderOutcome(None, None, code="cancelled")
    data = await deps.storage.read_generation(state.ctx, result.working_ref)
    return RenderOutcome(result, data, retried=rr.blocks > 0)


def _base_price(state: CampaignState) -> int:
    try:
        return state.deps.runs.platform.price("campaign")
    except Exception:  # noqa: BLE001
        return 0


def _account(state: CampaignState, rr: Any) -> None:
    state.used_credits += rr.used_credits
    state.used_usd += rr.used_usd
    state.operations += rr.operations
    state.discarded += rr.discarded


def image_actual(state: CampaignState) -> dict[str, Any]:
    from app.images.pricing import Pricing

    deps = state.deps
    reserved_image = max(0, state.run.reserved - _base_price(state))
    idr = deps.images.pricing.idr(state.used_usd) if deps.images is not None else 0
    return {
        "usd": round(state.used_usd, 6),
        "idr": idr,
        "credits": Pricing.actual_credits(state.used_credits, reserved_image),
        "operations": state.operations,
        "discarded": state.discarded,
    }


def actual_credits(state: CampaignState) -> int:
    return _base_price(state) + (image_actual(state)["credits"] if state.run.image else 0)


# Composite and candidates --------------------------------------------------------------------


def image_size(data: bytes) -> tuple[int, int]:
    from PIL import Image

    with Image.open(io.BytesIO(data)) as img:
        return img.size


def to_png(data: bytes, size: tuple[int, int] | None = None) -> bytes:
    from PIL import Image

    with Image.open(io.BytesIO(data)) as img:
        frame = img.convert("RGB")
        if size is not None and frame.size != size:
            frame = frame.resize(size, Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        frame.save(buf, format="PNG", compress_level=1)
        return buf.getvalue()


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def with_ai_marker(png: bytes) -> bytes:
    """Insert the 005 IPTC `DigitalSourceType = trainedAlgorithmicMedia` XMP (iTXt
    `XML:com.adobe.xmp`) into a PNG without re-encoding: pixels stay byte-identical (T083,
    FR-036). A PNG that already carries XMP is returned unchanged."""
    import struct
    import zlib

    from app.images.provenance import XMP_PACKET

    if not png.startswith(PNG_SIGNATURE):
        raise ValueError("candidate is not a PNG")
    if b"XML:com.adobe.xmp" in png:
        return png
    body = b"XML:com.adobe.xmp\x00\x00\x00\x00\x00" + XMP_PACKET.encode("utf-8")
    chunk = (
        struct.pack(">I", len(body))
        + b"iTXt"
        + body
        + struct.pack(">I", zlib.crc32(b"iTXt" + body) & 0xFFFFFFFF)
    )
    # After IHDR (signature 8 bytes + IHDR chunk 25 bytes), before any image data.
    ihdr_end = 8 + 4 + 4 + struct.unpack(">I", png[8:12])[0] + 4
    return png[:ihdr_end] + chunk + png[ihdr_end:]


async def composite_and_store(
    state: CampaignState,
    wctx: WorkflowContext,
    gen: Any,
) -> Candidate | None:
    """Composite the original cutout back (FR-034, FR-035), store the candidate blob and doc,
    and emit `candidate.ready`. The real product replaces any product the engine painted itself
    (`place_product`); otherwise it goes to the shot spec placement."""
    from app.campaign.composite import composite_back, place_product, placement_box

    if gen.data is None or state.cutout is None:
        return None
    size = image_size(gen.data)
    placement, scale = gen.box_scale
    planned = placement_box(size, placement, scale, state.cutout_wh)
    light = ((gen.spec or {}).get("lighting") or {}).get("source")
    # Pillow, NumPy and OpenCV work off the event loop (about 1 to 2 s per candidate on 1 vCPU).
    placed = await asyncio.to_thread(place_product, gen.data, state.cutout, planned)
    logger.info(
        "composite placement %s score %.3f box %s planned %s",
        placed.source,
        placed.score,
        list(placed.box),
        list(planned),
    )
    data, record = await asyncio.to_thread(
        composite_back,
        gen.data,
        state.cutout,
        placed.box,
        code_shadow=gen.path == "generate" and placed.source == "planned",
        light_source=light,
        erase=placed.erase,
    )
    composite = CompositeRecord.model_validate(
        {
            **record,
            "cutoutId": state.product.get("assetId") or "",
            "rawGenerationId": gen.generation_id,
            "placementSource": placed.source,
            "detectScore": round(placed.score, 4),
        }
    )
    ref = await state.deps.storage.put_candidate(
        state.ctx, state.run_id, gen.candidate_id, with_ai_marker(data), "image/png"
    )
    candidate = Candidate(
        id=gen.candidate_id,
        runId=state.run_id,
        index=gen.index,
        loop=gen.loop,
        stage=gen.stage,
        shotSpec=gen.spec or None,
        promptHash=gen.prompt_hash or None,
        references=gen.references,
        path=gen.path,
        generationId=gen.generation_id,
        composite=composite,
        workingRef=ref,
        safety=gen.safety if gen.safety in ("pass", "needs_review") else "pass",
        status="ready",
    )
    await put_candidate(state, candidate)
    await out(
        wctx,
        state,
        CampaignEmitter.candidate_ready_event(
            candidate_id=candidate.id,
            index=candidate.index,
            loop=candidate.loop,
            stage=candidate.stage,
            path=candidate.path,
            ref=ref,
            preset_id=(gen.spec or {}).get("presetId")
            or (state.brand.default_preset if state.brand else "auto_preset"),
            composited=True,
            generation_id=gen.generation_id,
            safety=candidate.safety,
            reference_count=len(gen.references),
        ),
    )
    return candidate


def _default_preset(state: CampaignState) -> str:
    return (state.brand.default_preset if state.brand else None) or "hp_jujur"


async def put_candidate(state: CampaignState, candidate: Candidate) -> None:
    """Write the engine-owned fields of a candidate. `chips` belong to the pick and chips
    endpoints: the stored list is re-read and kept, never overwritten by the run."""
    state.candidates[candidate.id] = candidate
    stored = await state.deps.repo.get_doc(state.ctx, candidate.id, "campaign_candidate")
    if stored is not None and stored.get("chips"):
        candidate.chips = list(dict.fromkeys([*stored["chips"], *candidate.chips]))
    doc = candidate.model_dump(mode="json", by_alias=True, exclude_none=True)
    await state.deps.repo.put_doc(state.ctx, doc)


async def set_status(state: CampaignState, candidate_id: str, status: str) -> None:
    """Change only `status` (re-reading the stored document, so concurrent chips are kept)."""
    candidate = state.candidates[candidate_id]
    candidate.status = status  # type: ignore[assignment]
    await put_candidate(state, candidate)


async def blocked_candidate(state: CampaignState, gen: Any) -> Candidate:
    candidate = Candidate(
        id=gen.candidate_id,
        runId=state.run_id,
        index=gen.index,
        loop=gen.loop,
        stage=gen.stage,
        shotSpec=gen.spec or None,
        promptHash=gen.prompt_hash or None,
        references=gen.references,
        path=gen.path,
        safety="blocked",
        status="blocked",
    )
    await put_candidate(state, candidate)
    return candidate


def new_candidate_id() -> str:
    return new_id("candidate")


def set_attrs(current: Any, **attrs: Any) -> None:
    set_span_attrs(current, **attrs)
