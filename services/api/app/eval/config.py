"""Eval configuration data (`evals/config/*.yaml`, feature 016 T005). Rules as data: budgets,
schedule, engine roles, estimate inputs, metric targets and study template."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import SERVICE_ROOT, Settings

EVAL_ROOT = SERVICE_ROOT / "evals"


class _Cfg(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class Budget(_Cfg):
    max_image_calls: int = Field(alias="maxImageCalls", ge=0, le=500)
    max_usd: float = Field(alias="maxUsd", ge=0, le=50)
    max_duration_s: int = Field(alias="maxDurationS", ge=60, le=21600)

    def as_doc(self) -> dict[str, Any]:
        return {
            "maxImageCalls": self.max_image_calls,
            "maxUsd": self.max_usd,
            "maxDurationS": self.max_duration_s,
        }


class Schedule(_Cfg):
    cron: str
    timezone: str
    tick_seconds: int = Field(default=60, alias="tickSeconds", ge=5, le=600)


class PostDeploy(_Cfg):
    delay_seconds: int = Field(default=60, alias="delaySeconds", ge=0, le=600)
    retry_window_seconds: int = Field(default=600, alias="retryWindowSeconds", ge=60)


class Estimate(_Cfg):
    expected_images_per_brief: float = Field(alias="expectedImagesPerBrief", ge=0)
    usd_per_image_call: dict[str, float] = Field(alias="usdPerImageCall")
    idr_per_usd: float = Field(alias="idrPerUsd", gt=0)

    def usd_per_image(self, engine_id: str) -> float:
        return self.usd_per_image_call.get(engine_id, self.usd_per_image_call.get("default", 0.06))


class EvalConfig(_Cfg):
    golden_set_id: str = Field(alias="goldenSetId")
    budget: Budget
    schedule: Schedule
    post_deploy: PostDeploy = Field(alias="postDeploy")
    brief_deadline_seconds: int = Field(alias="briefDeadlineSeconds", ge=60, le=3600)
    engines: dict[str, Any] = Field(default_factory=dict)
    planned: dict[str, Any] = Field(default_factory=dict)
    estimate: Estimate
    lock: dict[str, Any] = Field(default_factory=dict)
    retention: dict[str, Any] = Field(default_factory=dict)

    @property
    def lock_stale_seconds(self) -> int:
        # Never shorter than the longest legitimate silence between two heartbeats (one brief
        # deadline plus the Foundry wait in finalize) with a margin.
        floor = self.brief_deadline_seconds + 1800 + 600
        return max(int(self.lock.get("staleAfterSeconds", 11400)), floor)

    @property
    def result_days(self) -> int:
        return int(self.retention.get("resultDays", 365))

    def with_settings(self, settings: Settings) -> EvalConfig:
        """App settings (EVAL_MAX_*, EVAL_SCHEDULE_*) override the data defaults."""
        return self.model_copy(
            update={
                "budget": Budget(
                    maxImageCalls=settings.eval_max_image_calls,
                    maxUsd=settings.eval_max_usd,
                    maxDurationS=settings.eval_max_duration_s,
                ),
                "schedule": Schedule(
                    cron=settings.eval_schedule_cron,
                    timezone=settings.eval_schedule_tz,
                    tickSeconds=self.schedule.tick_seconds,
                ),
            }
        )


class MetricsConfig(_Cfg):
    targets: dict[str, float]
    pass_marks: dict[str, float] = Field(alias="passMarks")
    fidelity_rule_ids: list[str] = Field(alias="fidelityRuleIds")
    safety: dict[str, int]
    agreement: dict[str, int]

    @property
    def safety_severity(self) -> int:
        return int(self.safety.get("severityViolation", 2))

    @property
    def kappa_min_n(self) -> int:
        return int(self.agreement.get("minN", 5))

    @property
    def human_labels_for_source(self) -> int:
        return int(self.agreement.get("humanLabelsForSource", 10))


def _yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: expected a mapping")
    return data


@lru_cache
def eval_config(root: Path = EVAL_ROOT) -> EvalConfig:
    return EvalConfig.model_validate(_yaml(root / "config" / "eval.yaml"))


@lru_cache
def metrics_config(root: Path = EVAL_ROOT) -> MetricsConfig:
    return MetricsConfig.model_validate(_yaml(root / "config" / "eval_metrics.yaml"))


@lru_cache
def study_config(root: Path = EVAL_ROOT) -> dict[str, Any]:
    return _yaml(root / "config" / "study.yaml")
