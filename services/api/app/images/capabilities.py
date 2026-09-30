"""Value objects of the image engine layer (data-model.md, contracts/images/*).

`ImageCapabilities.model_dump(by_alias=True)` validates against
`contracts/images/image-capabilities.v1.schema.json`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel

Provider = Literal["aoai", "bfl", "mai"]
Stage = Literal["draft", "refine", "final", "probe"]
Operation = Literal["generate", "edit"]
Quality = Literal["low", "medium", "fixed"]
SizeMode = Literal["multiple_of_16", "fixed", "pixel_budget"]
Tri = Literal["yes", "no", "unverified"]
ReferenceRole = Literal["product_cutout", "style", "mascot", "scene", "logo"]
SafetyAction = Literal["pass", "needs_review", "discarded", "not_required"]

ENGINE_ID = re.compile(r"^[a-z0-9][a-z0-9.-]{2,40}$")
RATIO = re.compile(r"^[0-9]+(\.[0-9]+)?:[0-9]+(\.[0-9]+)?$")
REFERENCE_PRIORITY: tuple[str, ...] = ("product_cutout", "style", "mascot", "scene")


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")


class Size(CamelModel):
    width: int = Field(ge=16, le=8192)
    height: int = Field(ge=16, le=8192)

    @property
    def pixels(self) -> int:
        return self.width * self.height

    @property
    def megapixels(self) -> float:
        return self.pixels / 1_000_000

    def label(self) -> str:
        return f"{self.width}x{self.height}"


class ImageCapabilities(CamelModel):
    v: Literal[1] = 1
    engine_id: str
    provider: Provider
    deployment: str
    resource: Literal["eus2", "eus"]
    region: Literal["eastus2", "eastus"]
    preview: bool
    generate: bool
    edit: bool
    mask: bool
    max_reference_images: int = Field(ge=0, le=16)
    transparent_background: Tri
    size_mode: SizeMode
    fixed_sizes: list[Size] = Field(default_factory=list, max_length=8)
    min_edge: int = Field(ge=0)
    min_pixels: int = Field(default=0, ge=0)
    max_pixels: int = Field(ge=1)
    max_aspect: float = Field(ge=1, le=10)
    max_long_edge: int = Field(ge=16)
    quality_levels: list[Literal["low", "medium", "high", "fixed"]] = Field(min_length=1)
    streaming_partials: bool
    max_partial_images: int = Field(default=0, ge=0, le=3)
    builtin_content_filter: Tri
    c2pa: Literal["yes", "unverified"] = Field(alias="c2pa")
    rpm: int = Field(ge=0, le=1000)

    @field_validator("engine_id")
    @classmethod
    def _engine_id(cls, value: str) -> str:
        if not ENGINE_ID.match(value):
            raise ValueError("invalid engine id")
        return value

    @property
    def safety_required(self) -> bool:
        return self.builtin_content_filter != "yes"


class RenderTarget(CamelModel):
    ratio: str
    width: int = Field(ge=64, le=4000)
    height: int = Field(ge=64, le=4000)
    gen_width: int | None = Field(default=None, ge=64, le=4000)
    gen_height: int | None = Field(default=None, ge=64, le=4000)

    @field_validator("ratio")
    @classmethod
    def _ratio(cls, value: str) -> str:
        if not RATIO.match(value):
            raise ValueError("invalid ratio")
        return value

    @property
    def size(self) -> Size:
        return Size(width=self.width, height=self.height)

    @property
    def gen_request(self) -> Size | None:
        if self.gen_width and self.gen_height:
            return Size(width=self.gen_width, height=self.gen_height)
        return None


class PlanNeeds(CamelModel):
    edit: bool = False
    mask: bool = False
    max_refs: int = Field(default=0, ge=0, le=16)


class RenderPlan(CamelModel):
    """Callers (006) build the plan; the probe builds one target with one draft."""

    targets: list[RenderTarget] = Field(min_length=1, max_length=8)
    drafts_per_target: int = Field(default=2, ge=0, le=4)
    finals_per_target: int = Field(default=1, ge=0, le=4)
    reference_images: int = Field(default=0, ge=0, le=16)
    refine_cap: int | None = Field(default=None, ge=0, le=4)
    expected_refines: float | None = Field(default=None, ge=0, le=4)
    needs: PlanNeeds = Field(default_factory=PlanNeeds)


class CostEstimate(CamelModel):
    engine_id: str
    credits: int = Field(ge=0)
    idr: int = Field(ge=0)
    usd: float = Field(ge=0)
    approximate: bool
    price_table_version: str


@dataclass
class ImageReference:
    role: ReferenceRole
    data: bytes
    mime: str = "image/png"


@dataclass
class ImageOp:
    """One image operation requested by a caller (006 builds these from validated shot specs)."""

    stage: Stage
    operation: Operation
    prompt: str
    target: RenderTarget
    references: list[ImageReference] = field(default_factory=list)
    mask: bytes | None = None
    mask_optional: bool = False
    seed: int | None = None
    quality: str | None = None  # optional explicit request; refused above the stage policy


@dataclass
class SizePlan:
    request: Size
    target: Size
    method: Literal["none", "crop", "scale", "crop_scale"]
    upscale_pct: float = 0.0

    @property
    def soft(self) -> bool:
        return self.upscale_pct > 15.0


@dataclass
class SafetyDecision:
    required: bool
    action: SafetyAction
    worst: int | None = None
    categories: dict[str, int] | None = None
    source: Literal["content_safety", "builtin_filter", "none"] = "none"

    def as_doc(self) -> dict[str, Any]:
        return {
            "required": self.required,
            "action": self.action,
            "worst": self.worst,
            "categories": self.categories,
            "source": self.source,
        }

    @property
    def worst_category(self) -> str | None:
        if not self.categories:
            return None
        name, value = max(self.categories.items(), key=lambda kv: kv[1])
        return name if value > 0 else None


@dataclass
class ImageResult:
    """Returned by `ImageService.render` (contracts README, stable for 006)."""

    generation_id: str
    engine_id: str
    working_ref: dict[str, str]
    raw_ref: dict[str, str]
    safety: SafetyDecision
    provenance: dict[str, Any]
    capabilities: ImageCapabilities
    dropped_references: int = 0
    fallback_from: str | None = None
    credits: float = 0.0
    cost_usd: float = 0.0


@dataclass
class EngineChoice:
    """Admission result of `ImageService.resolve_engine`."""

    engine_id: str
    allow_fallback: bool
    requested: str | None = None
