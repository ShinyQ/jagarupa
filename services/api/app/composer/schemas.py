"""Api response models of the listing pack (contracts/composer/listing-pack.v1.schema.json)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SafeZoneView(_Model):
    top: int
    bottom: int
    left: int
    right: int


class CheckView(_Model):
    ruleId: str
    status: Literal["pass", "fail", "not_applicable", "not_evaluated", "delegated"]
    severity: Literal["BLOCKER", "MAJOR", "MINOR", "INFO"]
    messageKey: str
    verified: bool


class ListingPackCard(_Model):
    channelId: str
    labelKey: str
    composedAssetId: str | None = None
    status: Literal["composed", "blocked", "missing", "pending"]
    missingReason: str | None = None
    retakeTipKey: str | None = None
    generationMode: Literal["generate", "cutout_on_white", "real_photo_only"]
    width: int | None = None
    height: int | None = None
    bytes: int | None = None
    format: Literal["jpg", "png"] | None = None
    fileName: str | None = None
    safeZone: SafeZoneView | None = None
    platformCrops: list[str] = Field(default_factory=list)
    packVerified: bool
    apiPublishable: bool | None = None
    exportable: bool
    needsConfirmation: bool = False
    lockReason: (
        Literal[
            "approval_not_available",
            "approval_withdrawn",
            "open_blocker",
            "not_eligible",
            "missing",
        ]
        | None
    ) = None
    checks: list[CheckView]
    uploadGuideKey: str | None = None
    maxCount: int | None = None


class Caption(_Model):
    lang: Literal["id", "en"]
    text: str
    hashtags: list[str] | None = None


class ListingPack(_Model):
    schemaVersion: Literal[1]
    runId: str
    approval: Literal[
        "pending_approval", "approved", "withdrawn", "changes_requested", "not_available"
    ]
    composition: Literal["done", "pending", "failed", "not_applicable"]
    catalogVersion: int
    cards: list[ListingPackCard]
    captions: list[Caption]
    zipAvailable: bool | None = None


class ListingPackLink(_Model):
    url: str
    expiresAt: str
    fileName: str
    bytes: int
