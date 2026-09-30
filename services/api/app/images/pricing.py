"""Price table, estimates and credits (FR-016 to FR-020, FR-027, research R6).

Estimates price the typical plan (drafts, finals, expected refines) for the IDR shown to the
seller and the maximum plan (refines at the iteration cap) for the credits reserved at admission.
Targets that share a ratio are generated once and fitted by crop or downscale (FR-027).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from app.images import sizing
from app.images.capabilities import CostEstimate, RenderPlan, RenderTarget, Size
from app.images.quality import ImagePolicy, engine_quality

if TYPE_CHECKING:
    from app.images.catalog import ImageCatalog

REF_MP = 1.0  # assumed reference image size in megapixels (callers downscale references)


class TokenMeters(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    text_in: float = Field(alias="textIn")
    image_in: float = Field(alias="imageIn")
    cached_image_in: float = Field(default=0.0, alias="cachedImageIn")
    image_out: float = Field(alias="imageOut")


class PerMP(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    first_mp: float = Field(alias="firstMP")
    extra_mp: float = Field(alias="extraMP")
    ref_mp: float = Field(default=0.0, alias="refMP")


class EnginePrice(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    approximate: bool = True
    token_meters: TokenMeters | None = Field(default=None, alias="tokenMeters")
    output_tokens_per_mp: dict[str, float] | None = Field(default=None, alias="outputTokensPerMP")
    input_tokens_per_ref_mp: float = Field(default=0.0, alias="inputTokensPerRefMP")
    per_mp: PerMP | None = Field(default=None, alias="perMP")
    per_image: float | None = Field(default=None, alias="perImage")


class PriceTable(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    price_table_version: str = Field(alias="priceTableVersion")
    fx_idr_per_usd: int = Field(gt=0, alias="fxIdrPerUsd")
    idr_rounding: int = Field(default=10, gt=0, alias="idrRounding")
    content_safety_per_image_usd: float = Field(ge=0, alias="contentSafetyPerImageUsd")
    credits_per_quality: dict[str, float] = Field(alias="creditsPerQuality")
    text_tokens_per_op: int = Field(default=150, ge=0, alias="textTokensPerOp")
    engines: dict[str, EnginePrice]

    @classmethod
    def load(cls, path: Path) -> PriceTable:
        with path.open(encoding="utf-8") as handle:
            return cls.model_validate(yaml.safe_load(handle))


@dataclass(frozen=True)
class PlannedOp:
    stage: Literal["draft", "refine", "final", "probe"]
    operation: Literal["generate", "edit"]
    quality: str  # engine-level quality (low, medium, fixed)
    request: Size
    references: int
    count: float = 1.0


@dataclass
class Usage:
    input_text_tokens: int | None = None
    input_image_tokens: int | None = None
    output_tokens: int | None = None
    megapixels: float | None = None
    images: int = 1
    source: Literal["provider", "computed", "estimated"] = "estimated"

    def as_doc(self) -> dict:
        return {
            "inputTextTokens": self.input_text_tokens,
            "inputImageTokens": self.input_image_tokens,
            "outputTokens": self.output_tokens,
            "megapixels": None if self.megapixels is None else round(self.megapixels, 4),
            "images": self.images,
            "source": self.source,
        }


def ratio_key(target: RenderTarget) -> tuple[int, int]:
    g = math.gcd(target.width, target.height)
    return target.width // g, target.height // g


def generation_targets(plan: RenderPlan) -> list[RenderTarget]:
    """One generation per ratio: the largest target of each ratio is generated, smaller ones are
    fitted from it (FR-027)."""
    by_ratio: dict[str, RenderTarget] = {}
    for target in plan.targets:
        key = target.ratio
        current = by_ratio.get(key)
        if current is None or target.width * target.height > current.width * current.height:
            by_ratio[key] = target
    return list(by_ratio.values())


class Pricing:
    def __init__(self, table: PriceTable, policy: ImagePolicy, catalog: ImageCatalog) -> None:
        self.table = table
        self.policy = policy
        self.catalog = catalog
        for engine_id in catalog.engines:
            if engine_id not in table.engines:
                raise ValueError(f"image_pricing.yaml has no price for {engine_id}")

    # Planning -------------------------------------------------------------------------------

    def planned_ops(self, engine_id: str, plan: RenderPlan, typical: bool) -> list[PlannedOp]:
        caps = self.catalog.capabilities(engine_id)
        qmap = self.catalog.config(engine_id).quality_map
        refines = (
            (
                plan.expected_refines
                if plan.expected_refines is not None
                else self.policy.expected_refines
            )
            if typical
            else (plan.refine_cap if plan.refine_cap is not None else self.policy.iteration_cap)
        )
        ops: list[PlannedOp] = []
        refs = min(plan.reference_images, caps.max_reference_images)
        for target in generation_targets(plan):
            request = sizing.plan(caps, target.size, target.gen_request).request
            draft_q = engine_quality(qmap, self.policy.resolve("draft"))
            final_q = engine_quality(qmap, self.policy.resolve("final"))
            refine_q = engine_quality(qmap, self.policy.resolve("refine"))
            op = "edit" if refs else "generate"
            if plan.drafts_per_target:
                ops.append(PlannedOp("draft", op, draft_q, request, refs, plan.drafts_per_target))
            if plan.finals_per_target:
                ops.append(PlannedOp("final", op, final_q, request, refs, plan.finals_per_target))
            if refines and caps.edit:
                edit_refs = min(refs + 1, max(1, caps.max_reference_images))
                ops.append(PlannedOp("refine", "edit", refine_q, request, edit_refs, refines))
        return ops

    # Unit prices ----------------------------------------------------------------------------

    def _measured(self, engine_id: str) -> dict[str, float] | None:
        return self.catalog.parity_entry(engine_id).measured_prices

    def approximate(self, engine_id: str) -> bool:
        return self._measured(engine_id) is None and self.table.engines[engine_id].approximate

    def expected_usage(self, engine_id: str, op: PlannedOp) -> Usage:
        price = self.table.engines[engine_id]
        mp = op.request.megapixels
        if price.token_meters is not None and price.output_tokens_per_mp:
            out = price.output_tokens_per_mp.get(op.quality, 0.0) * mp
            return Usage(
                input_text_tokens=self.table.text_tokens_per_op,
                input_image_tokens=round(op.references * price.input_tokens_per_ref_mp * REF_MP),
                output_tokens=round(out),
                megapixels=mp,
                source="estimated",
            )
        return Usage(megapixels=mp + op.references * REF_MP, source="estimated")

    def usage_cost(
        self, engine_id: str, usage: Usage, request: Size, quality: str, refs: int
    ) -> float:
        """USD for one operation from provider usage (tokens) or delivered megapixels."""
        measured = self._measured(engine_id)
        safety = (
            self.table.content_safety_per_image_usd
            if self.catalog.capabilities(engine_id).safety_required
            else 0.0
        )
        if measured is not None and quality in measured:
            return measured[quality] * request.megapixels + safety
        price = self.table.engines[engine_id]
        if price.token_meters is not None:
            m = price.token_meters
            text = usage.input_text_tokens or 0
            image = usage.input_image_tokens or 0
            out = usage.output_tokens
            if out is None:
                out = (price.output_tokens_per_mp or {}).get(quality, 0.0) * request.megapixels
            usd = (text * m.text_in + image * m.image_in + out * m.image_out) / 1_000_000
            return usd + safety
        if price.per_mp is not None:
            out_mp = request.megapixels
            usd = price.per_mp.first_mp + price.per_mp.extra_mp * math.ceil(max(0.0, out_mp - 1.0))
            usd += price.per_mp.ref_mp * refs * math.ceil(REF_MP)
            return usd + safety
        return (price.per_image or 0.0) + safety

    def op_cost(self, engine_id: str, op: PlannedOp) -> float:
        usage = self.expected_usage(engine_id, op)
        return self.usage_cost(engine_id, usage, op.request, op.quality, op.references)

    def op_credits(self, engine_id: str, quality: str) -> float:
        base = self.table.credits_per_quality.get(quality, self.table.credits_per_quality["medium"])
        return base * self.catalog.config(engine_id).credit_multiplier

    # Estimates ------------------------------------------------------------------------------

    def idr(self, usd: float) -> int:
        step = self.table.idr_rounding
        return int(math.ceil(round(usd * self.table.fx_idr_per_usd, 6) / step) * step)

    def estimate(self, engine_id: str, plan: RenderPlan) -> CostEstimate:
        typical = sum(
            self.op_cost(engine_id, op) * op.count for op in self.planned_ops(engine_id, plan, True)
        )
        credits = sum(
            self.op_credits(engine_id, op.quality) * op.count
            for op in self.planned_ops(engine_id, plan, False)
        )
        return CostEstimate(
            engine_id=engine_id,
            credits=int(math.ceil(round(credits, 6))),
            idr=self.idr(typical),
            usd=round(typical, 6),
            approximate=self.approximate(engine_id),
            price_table_version=self.table.price_table_version,
        )

    @staticmethod
    def actual_credits(used: float, reserved: int) -> int:
        """Whole credits for the operations actually completed, capped at the reservation."""
        return min(reserved, int(math.ceil(round(used, 6))))
