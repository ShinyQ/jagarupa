"""Plan and price configuration loaded from `config/platform.yaml` (FR-052)."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field


class PlanConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    weight: float = Field(default=1, gt=0, le=100)
    max_active_runs: int = Field(default=1, ge=1, alias="maxActiveRuns")
    max_queued_runs: int = Field(default=3, ge=0, alias="maxQueuedRuns")
    grant_credits: int = Field(default=0, ge=0, alias="grantCredits")


class PlatformConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    plans: dict[str, PlanConfig]
    run_kind_prices: dict[str, int] = Field(alias="runKindPrices")

    @classmethod
    def load(cls, path: Path) -> PlatformConfig:
        with path.open(encoding="utf-8") as handle:
            return cls.model_validate(yaml.safe_load(handle))

    def plan(self, name: str) -> PlanConfig:
        return self.plans.get(name) or self.plans["free"]

    def price(self, kind: str) -> int:
        if kind not in self.run_kind_prices:
            raise KeyError(f"No price configured for run kind {kind}")
        return self.run_kind_prices[kind]
