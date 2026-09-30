"""Quality policy as data (FR-021 to FR-023, research R4): one policy for every tenant from
`config/platform.yaml` `images`; `high` is never requested."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

from app.core.errors import JrError

QUALITY_ORDER = {"low": 0, "medium": 1, "fixed": 1, "high": 2, "xhigh": 3, "max": 4}


class ImagePolicy(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    quality: dict[str, str]
    quality_ceiling: str = Field(default="medium", alias="qualityCeiling")
    iteration_cap: int = Field(default=2, ge=0, le=4, alias="iterationCap")
    expected_refines: float = Field(default=0.5, ge=0, le=4, alias="expectedRefines")
    auto_fallback_default: bool = Field(default=True, alias="autoFallbackDefault")
    wait_budget_seconds: float = Field(default=45, gt=0, alias="waitBudgetSeconds")
    max_wait_seconds: float = Field(default=180, gt=0, alias="maxWaitSeconds")
    client_timeout_seconds: float = Field(default=120, gt=0, alias="clientTimeoutSeconds")
    throttle_retries: int = Field(default=2, ge=0, le=5, alias="throttleRetries")
    progress_interval_seconds: float = Field(default=3, gt=0, alias="progressIntervalSeconds")
    safer_suffix: str = Field(alias="saferSuffix")
    no_text_suffix: str = Field(alias="noTextSuffix")
    default_plan: dict = Field(default_factory=dict, alias="defaultPlan")

    @classmethod
    def load(cls, path: Path) -> ImagePolicy:
        with path.open(encoding="utf-8") as handle:
            raw = yaml.safe_load(handle)
        policy = cls.model_validate(raw["images"])
        policy.check()
        return policy

    def check(self) -> None:
        if QUALITY_ORDER.get(self.quality_ceiling, 99) > QUALITY_ORDER["medium"]:
            raise ValueError("images.qualityCeiling must not exceed medium (constitution IX)")
        for stage, level in self.quality.items():
            if QUALITY_ORDER.get(level, 99) > QUALITY_ORDER[self.quality_ceiling]:
                raise ValueError(f"images.quality.{stage}={level} exceeds the quality ceiling")

    def resolve(self, stage: str) -> str:
        if stage not in self.quality:
            raise JrError("IMAGE_PLAN_INVALID", details={"fields": {"stage": stage}})
        return self.quality[stage]

    def guard(self, stage: str, quality: str) -> str:
        """Refuse any quality above the stage policy (`IMAGE_QUALITY_CEILING`)."""
        allowed = self.resolve(stage)
        if QUALITY_ORDER.get(quality, 99) > QUALITY_ORDER[allowed]:
            raise QualityCeilingError(stage, quality)
        return quality


class QualityCeilingError(Exception):
    code = "IMAGE_QUALITY_CEILING"

    def __init__(self, stage: str, quality: str) -> None:
        super().__init__(f"quality {quality} above policy for stage {stage}")
        self.stage = stage
        self.quality = quality


def engine_quality(quality_map: dict[str, str], level: str) -> str:
    """Map a policy level (`low`, `medium`) to the engine's own control (FR-023)."""
    return quality_map.get(level, "fixed")
