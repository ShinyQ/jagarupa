"""Library configuration data (`config/library.yaml`, constitution III). One set, no tier."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field


class _Cfg(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Caps(_Cfg):
    maxBatchFiles: int = Field(ge=1, le=30)
    maxFileBytes: int = Field(ge=1)
    maxActiveAssets: int = Field(ge=1)
    maxIngestPer30Days: int = Field(ge=1)


class ExposureCfg(_Cfg):
    darkMean: float
    brightMean: float
    clipShareMax: float
    backlitDelta: float


class ResolutionCfg(_Cfg):
    fullShortSide: int
    lowShortSide: int


class QualityCfg(_Cfg):
    weights: dict[str, float]
    bands: dict[str, int]
    blurVarianceMin: float
    blurVarianceMax: float
    resolution: ResolutionCfg
    exposure: ExposureCfg
    framingDefault: int = Field(ge=0, le=100)

    def band(self, score: int) -> str:
        if score >= self.bands["good"]:
            return "good"
        if score >= self.bands["fair"]:
            return "fair"
        return "poor"


class TipTrigger(_Cfg):
    subScore: str | None = None
    below: int | None = None
    exposure: str | None = None
    framingIssue: str | None = None
    cutoutReason: str | None = None


class TipCfg(_Cfg):
    id: str
    trigger: TipTrigger


class RetakeTipsCfg(_Cfg):
    maxTips: int = Field(ge=1, le=3)
    catalog: list[TipCfg]

    @property
    def ids(self) -> list[str]:
        return [tip.id for tip in self.catalog]


class DuplicatesCfg(_Cfg):
    phashMax: int
    imageCosMin: float
    phashOnlyMax: int
    knn: int


class ClustersCfg(_Cfg):
    imageCosJoin: float
    nameSimMin: float
    imageCosAlone: float
    knn: int


class CutoutCfg(_Cfg):
    fgMin: float
    fgMax: float
    dominantComponentMin: float
    holesMax: float
    inferenceLongEdge: int


class ColorsCfg(_Cfg):
    k: int
    iterations: int
    sampleLongEdge: int
    mergeDeltaE: float


class ImagesCfg(_Cfg):
    workingLongEdge: int
    thumbLongEdge: int
    modelLongEdge: int


class ConcurrencyCfg(_Cfg):
    assetsPerRun: int = Field(ge=1)
    modelCalls: int = Field(ge=1)
    segmenterWorkers: int = Field(ge=1)


class SegmenterCfg(_Cfg):
    model: str
    fallbackModel: str


class BatchCfg(_Cfg):
    expiryMinutes: int
    keepCommittedDays: int


class ReconcileCfg(_Cfg):
    intervalSeconds: int
    imageVectorRetryMinutes: int
    imageVectorMaxRetries: int
    quarantinePurgeDays: int


class LibraryConfig(_Cfg):
    version: int
    caps: Caps
    acceptedMimes: list[str]
    categories: list[str]
    productCategories: list[str]
    consentCategories: list[str]
    quality: QualityCfg
    retakeTips: RetakeTipsCfg
    duplicates: DuplicatesCfg
    clusters: ClustersCfg
    cutout: CutoutCfg
    colors: ColorsCfg
    images: ImagesCfg
    concurrency: ConcurrencyCfg
    segmenter: SegmenterCfg
    batch: BatchCfg
    reconcile: ReconcileCfg

    @classmethod
    def load(cls, path: Path) -> LibraryConfig:
        with path.open(encoding="utf-8") as handle:
            data: dict[str, Any] = yaml.safe_load(handle)
        return cls.model_validate(data)

    def is_product(self, category: str) -> bool:
        return category in self.productCategories


@lru_cache
def load_library_config(path: str) -> LibraryConfig:
    return LibraryConfig.load(Path(path))
