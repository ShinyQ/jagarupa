"""Guardian hook implementations (T022, T035, T051, contracts/README "Hook implementations").

`GuardianGateImpl` implements the 006 `GuardianGate` for stage `in_loop` and `FinalGateImpl` the
006 `FinalGate` for stage `final`; `install` registers both through `hooks.register` at api
startup (the workflow never imports this slice). The in-loop gate reads the candidate composite,
the 003 cutout and label text, the previous loop's verdict and the loop cap from the rubric; it
appends the brand fingerprint when the loop ends. The final gate validates each
`composed-asset-input.v1`, evaluates assets at concurrency 2 and returns the worst verdict.
"""

from __future__ import annotations

import asyncio
import io
import logging
import re
from typing import TYPE_CHECKING, Any

import numpy as np
from PIL import Image
from pydantic import ValidationError

from app.campaign import hooks
from app.campaign.hooks.guardian import not_evaluated
from app.campaign.models import CampaignBrief, Finding, GuardianVerdict
from app.guardian.engine import Evaluation, GuardianEngine, Subject
from app.guardian.evidence import asset_run_id
from app.guardian.models import ComposedAssetInput
from app.guardian.repository import append_fingerprint, encode_embedding

if TYPE_CHECKING:
    from app.campaign.hooks.base import BrandContext, ComposeResult, GuardianStage
    from app.campaign.models import Candidate, StructuredBrief
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

FINAL_CONCURRENCY = 2
VERDICT_ORDER = {"fail": 3, "refine": 2, "not_evaluated": 1, "pass": 0}


def loop_cap(brand: BrandContext) -> int:
    refine = (brand.rubric or {}).get("refine") or {}
    return max(1, min(2, int(refine.get("max_loops") or 2)))


def box_from_composite(candidate: Candidate, size: tuple[int, int]) -> tuple[float, ...] | None:
    """Normalized composite box clipped to the frame (composite-back may paste a product that the
    engine drew at the frame edge partly outside it; the checks restore the cut part from the
    cutout aspect, see `product_rect`)."""
    comp = candidate.composite
    if comp is None:
        return None
    w, h = size
    x, y, bw, bh = comp.box
    if w <= 0 or h <= 0 or bw <= 0 or bh <= 0:
        return None
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(w, x + bw), min(h, y + bh)
    if x1 <= x0 or y1 <= y0:
        return None
    return (x0 / w, y0 / h, (x1 - x0) / w, (y1 - y0) / h)


def trimmed_cutout(cutout: bytes) -> bytes:
    """The cutout cropped to its alpha bbox, as the 006 composite pastes it: the composite box is
    the tight product box, so the mask and the fidelity crop must use the same tight cutout."""
    from app.campaign.composite import trim_cutout

    try:
        return trim_cutout(cutout)[0]
    except Exception:  # noqa: BLE001 - an unreadable cutout is reported by the checks
        return cutout


def mask_from_cutout(
    cutout: bytes, box: tuple[float, ...], size: tuple[int, int]
) -> np.ndarray | None:
    """Product alpha at the evaluated image size (tight cutout fitted into the composite box,
    including the part a frame edge cut off)."""
    from app.guardian.checks.code._img import product_rect

    try:
        with Image.open(io.BytesIO(trimmed_cutout(cutout))) as img:
            alpha = img.convert("RGBA").getchannel("A")
            w, h = size
            x0, y0, x1, y1 = product_rect(box, w, h, alpha.width / max(1, alpha.height))
            bw, bh = max(1, round(x1 - x0)), max(1, round(y1 - y0))
            alpha = alpha.resize((bw, bh))
            canvas = Image.new("L", (w, h), 0)
            canvas.paste(alpha, (round(x0), round(y0)))
            return np.asarray(canvas, dtype=np.float32) / 255.0
    except Exception:  # noqa: BLE001 - fidelity falls back to the box
        return None


def library_asset_id(ref: str) -> str | None:
    """Library cutout refs from 009: `library/<assetId>/cutout` or a bare `la-...` id."""
    match = re.match(r"^(?:library/)?(la-[0-9A-Za-z]{10,40})(?:/cutout)?$", ref or "")
    return match.group(1) if match else None


def brief_numbers(brief: dict[str, Any]) -> list[int]:
    out: set[int] = set()
    for key in ("priceIdr",):
        if isinstance(brief.get(key), int):
            out.add(brief[key])
    promo = brief.get("promo") or {}
    for key in ("percent", "normalPriceIdr", "promoPriceIdr"):
        if isinstance(promo.get(key), int):
            out.add(promo[key])
    for fact in brief.get("facts") or []:
        for num in re.findall(r"\d[\d.]*", str(fact)):
            digits = num.replace(".", "")
            if digits.isdigit():
                out.add(int(digits))
    return sorted(out)


class _Inputs:
    """Reads the tenant's product, candidate and run inputs (never another tenant's)."""

    def __init__(self, storage: Any, library: Any, evidence: Any, runs: Any) -> None:
        self.storage = storage
        self.library = library
        self.evidence = evidence
        self.runs = runs

    async def cutout(self, ctx: TenantContext, asset_id: str | None) -> tuple[bytes | None, Any]:
        if not asset_id or self.library is None:
            return None, None
        try:
            found = await self.library.repo.get_asset(ctx, asset_id)
            if found is None:
                return None, None
            asset = found[0]
            if asset.cutout.file is None:
                return None, asset
            data = await self.library.blobs.get(ctx, asset.cutout.file)
            return await asyncio.to_thread(trimmed_cutout, data), asset
        except Exception:  # noqa: BLE001 - fidelity reported unavailable
            logger.warning("guardian cutout unavailable for %s", asset_id)
            return None, None

    async def brief(self, ctx: TenantContext, run_id: str) -> dict[str, Any]:
        if self.runs is None:
            return {}
        try:
            run = await self.runs.get(ctx, run_id)
        except Exception:  # noqa: BLE001
            return {}
        return dict(run.input) if run is not None and isinstance(run.input, dict) else {}


def campaign_brief(raw: dict[str, Any]) -> CampaignBrief | None:
    """The run's CampaignBrief for rules conditions; None when the input is not a campaign brief."""
    if not raw:
        return None
    try:
        return CampaignBrief.model_validate(raw)
    except ValidationError:
        return None


def _size(data: bytes) -> tuple[int, int]:
    with Image.open(io.BytesIO(data)) as img:
        return img.size


class GuardianGateImpl:
    def __init__(self, engine: GuardianEngine, inputs: _Inputs) -> None:
        self.engine = engine
        self.inputs = inputs

    async def _previous(self, ctx: TenantContext, run_id: str, loop: int) -> dict[str, Any] | None:
        if loop == 0:
            return None
        docs = await self.engine.deps.repo.list_run_verdicts(ctx, run_id)
        earlier = [d for d in docs if d.get("stage") == "in_loop" and d.get("loop", 0) < loop]
        return max(earlier, key=lambda d: (d.get("loop", 0), d.get("createdAt", "")), default=None)

    async def evaluate(
        self,
        ctx: TenantContext,
        candidate: Candidate,
        structured_brief: StructuredBrief | None,
        brand: BrandContext,
        stage: GuardianStage,
        loop: int,
    ) -> GuardianVerdict:
        if not candidate.workingRef:
            return not_evaluated()
        image = await self.inputs.storage.read(ctx, candidate.workingRef)
        size = _size(image)
        box = box_from_composite(candidate, size)
        asset_id = candidate.composite.cutoutId if candidate.composite else None
        cutout, asset = await self.inputs.cutout(ctx, asset_id)
        cap = loop_cap(brand)
        subject = Subject(
            stage="in_loop",
            run_id=candidate.runId,
            subject_id=candidate.id,
            candidate_id=candidate.id,
            loop=loop,
            attempt=1,
            image=image,
            brand=brand,
            product_box=box,  # type: ignore[arg-type]
            product_mask=(
                await asyncio.to_thread(mask_from_cutout, cutout, box, size)
                if cutout and box
                else None
            ),
            cutout=cutout,
            composited=candidate.composite is not None,
            label_text=(asset.description.ocrText if asset and asset.description else None),
            sku_cluster_id=getattr(asset, "skuClusterId", None),
            shot_spec=(
                candidate.shotSpec.model_dump(mode="json", by_alias=True)
                if candidate.shotSpec
                else None
            ),
            candidate_safety=candidate.safety,
            brief_facts=list(structured_brief.facts) if structured_brief else [],
            loops_left=loop < cap,
            previous=await self._previous(ctx, candidate.runId, loop),
            brief=campaign_brief(await self.inputs.brief(ctx, candidate.runId)),
        )
        result = await self.engine.evaluate(ctx, subject)
        await self._fingerprint(ctx, subject, result, cap)
        return result.verdict

    async def _fingerprint(
        self, ctx: TenantContext, subject: Subject, result: Evaluation, cap: int
    ) -> None:
        """Append once when the in-loop verdict ends the loop (FR-013 sameness history)."""
        if result.fingerprint is None or result.stored:
            return
        regenerate = any(f.fix == "regenerate" for f in result.verdict.findings)
        if not (result.verdict.verdict == "pass" or not regenerate or subject.loop >= cap):
            return
        fp = result.fingerprint
        try:
            await append_fingerprint(
                self.engine.deps.repo,
                ctx,
                subject.brand.brand_id,
                {
                    "candidateRef": f"runs/{subject.run_id}/candidates/{subject.candidate_id}",
                    "runId": subject.run_id,
                    "phash": fp.get("phash"),
                    "embedding": encode_embedding(fp.get("embedding")),
                    "centroid": fp.get("centroid"),
                    "centered": bool(fp.get("centered")),
                    "createdAt": result.doc.get("createdAt"),
                },
            )
        except Exception:  # noqa: BLE001 - history is best effort
            logger.warning("guardian fingerprint append failed")


class FinalGateImpl:
    def __init__(self, engine: GuardianEngine, inputs: _Inputs) -> None:
        self.engine = engine
        self.inputs = inputs

    async def _attempt(self, ctx: TenantContext, run_id: str, subject_id: str) -> int:
        docs = await self.engine.deps.repo.list_run_verdicts(ctx, run_id)
        done = [d for d in docs if d.get("stage") == "final" and d.get("subjectId") == subject_id]
        return min(2, len(done) + 1)

    async def _one(
        self, ctx: TenantContext, asset: ComposedAssetInput, brand: BrandContext
    ) -> Evaluation | None:
        run_id = asset_run_id(asset.assetRef)
        if run_id is None or self.inputs.evidence is None:
            logger.warning("final gate: composed asset ref outside the run layout")
            return None
        image = await self.inputs.evidence.read_asset(ctx, asset.assetRef)
        placement = asset.productPlacements[0] if asset.productPlacements else None
        cutout = None
        label = None
        if placement is not None:
            library_id = library_asset_id(placement.cutoutRef)
            if library_id is not None:
                cutout, found = await self.inputs.cutout(ctx, library_id)
                label = found.description.ocrText if found and found.description else None
            elif asset_run_id(placement.cutoutRef) is not None:
                cutout = await asyncio.to_thread(
                    trimmed_cutout, await self.inputs.evidence.read_asset(ctx, placement.cutoutRef)
                )
        brief = await self.inputs.brief(ctx, run_id)
        size = _size(image)
        box = tuple(placement.box) if placement else None
        subject = Subject(
            stage="final",
            run_id=run_id,
            subject_id=asset.composedAssetId,
            candidate_id=asset.candidateId,
            loop=0,
            attempt=await self._attempt(ctx, run_id, asset.composedAssetId),
            image=image,
            brand=brand,
            product_box=box,  # type: ignore[arg-type]
            product_mask=(
                await asyncio.to_thread(mask_from_cutout, cutout, box, size)
                if cutout and box
                else None
            ),
            cutout=cutout,
            composited=True,
            label_text=label,
            sku_cluster_id=placement.skuClusterId if placement else None,
            composed=asset,
            copy_texts=[c.text for c in asset.approvedCopy if c.role != "disclaimer"],
            brief_facts=[str(f) for f in brief.get("facts") or []],
            brief_numbers=brief_numbers(brief),
            loops_left=False,
            brief=campaign_brief(brief),
        )
        return await self.engine.evaluate(ctx, subject)

    async def evaluate(
        self, ctx: TenantContext, composed: ComposeResult, brand: BrandContext
    ) -> GuardianVerdict:
        assets: list[ComposedAssetInput] = []
        skipped = 0
        for raw in composed.assets or []:
            try:
                assets.append(ComposedAssetInput.model_validate(raw))
            except ValidationError:
                skipped += 1
                logger.warning("final gate: composed asset input does not match the contract")
        if not assets:
            return not_evaluated()
        slots = asyncio.Semaphore(FINAL_CONCURRENCY)

        async def guarded(asset: ComposedAssetInput) -> Evaluation | None:
            async with slots:
                return await self._one(ctx, asset, brand)

        evaluated = await asyncio.gather(*(guarded(a) for a in assets))
        results = [r for r in evaluated if r]
        skipped += len(evaluated) - len(results)
        if not results:
            return not_evaluated()
        return merge_final(results, skipped)


def merge_final(results: list[Evaluation], skipped: int = 0) -> GuardianVerdict:
    """Run-level final verdict (FR-043): the worst asset verdict, carrying the findings of every
    asset (so post findings of any channel reach the one re-compose) and never a pass when an
    asset could not be evaluated (FR-048)."""
    ordered = sorted(
        results,
        key=lambda r: (
            -VERDICT_ORDER.get(r.verdict.verdict, 0),
            not any(f.fix == "post" for f in r.verdict.findings),
        ),
    )
    worst = ordered[0].verdict
    findings = list(worst.findings)
    seen = {(f.ruleId, tuple(f.region or ())) for f in findings}
    for other in ordered[1:]:
        for f in other.verdict.findings:
            key = (f.ruleId, tuple(f.region or ()))
            if key not in seen:
                seen.add(key)
                findings.append(f)
    verdict = worst.verdict
    if skipped:
        findings.append(
            Finding(
                ruleId="GRD-GATE-01",
                checkId="GRD-GATE-01",
                severity="INFO",
                fix="none",
                targetAgent="none",
                messageKey="guardian.rules.GRD-GATE-01.seller",
                params={"gate": "channel"},
                gate="channel",
                method="code",
                needsReview=True,
            )
        )
        if verdict == "pass":
            verdict = "refine"
    rank = {"BLOCKER": 3, "MAJOR": 2, "MINOR": 1, "INFO": 0}
    findings.sort(key=lambda f: -rank.get(f.severity, 0))
    return worst.model_copy(update={"verdict": verdict, "findings": findings[:50]})


def install(engine: GuardianEngine, storage: Any, library: Any, evidence: Any, runs: Any) -> None:
    """Register the Guardian hooks (feature registrations win over the 006 defaults)."""
    inputs = _Inputs(storage, library, evidence, runs)
    hooks.register("guardian", GuardianGateImpl(engine, inputs))
    hooks.register("final_gate", FinalGateImpl(engine, inputs))
