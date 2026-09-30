"""Pydantic mirrors of the frozen channel schemas (contracts/channels/validate-channel-spec.*.v1 and
the `ChannelCatalogView` of openapi.composer.yaml)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

CHANNEL_ID = r"^[a-z][a-z0-9_]{2,40}$"
RULE_ID = r"^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$"
Status = Literal["pass", "fail", "not_applicable", "not_evaluated", "delegated"]
Severity = Literal["BLOCKER", "MAJOR", "MINOR", "INFO"]
NormalizedBox = Annotated[
    list[Annotated[float, Field(ge=0, le=1)]], Field(min_length=4, max_length=4)
]


class _Flat(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ValidateChannelSpecRequest(_Flat):
    channelId: str = Field(pattern=CHANNEL_ID)
    imageRef: str | None = Field(default=None, max_length=512)
    imageBase64: str | None = Field(
        default=None, max_length=11_200_000, description="JPEG or PNG, at most 8 MB decoded"
    )
    composedAssetId: str | None = Field(default=None, pattern=r"^ca-[0-9A-Za-z]{10,40}$")
    checks: list[Annotated[str, Field(pattern=r"^CH-[0-9]{3}$")]] | None = Field(
        default=None, max_length=40
    )
    lang: Literal["id", "en"] | None = None

    @field_validator("checks")
    @classmethod
    def _unique(cls, value: list[str] | None) -> list[str] | None:
        if value is not None and len(set(value)) != len(value):
            raise ValueError("checks must be unique")
        return value


class ChannelCheckResult(_Flat):
    ruleId: str = Field(pattern=RULE_ID)
    status: Status
    severity: Severity
    method: Literal["code", "vision", "code_vision"]
    reason: (
        Literal[
            "lineage_unavailable",
            "ocr_unavailable",
            "vision_delegated",
            "not_activated",
            "input_missing",
        ]
        | None
    ) = None
    fix: Literal["post", "regenerate", "input", "none"] | None = None
    targetAgent: Literal["composer", "art_director", "user", "none"] | None = None
    messageKey: str = Field(pattern=r"^[a-z][a-zA-Z0-9_.-]{2,127}$")
    params: dict[str, str | int | float | bool] | None = Field(default=None, max_length=8)
    expected: str | None = Field(default=None, max_length=120)
    actual: str | None = Field(default=None, max_length=120)
    region: NormalizedBox | None = None
    visionInstruction: str | None = Field(default=None, max_length=600)
    verified: bool
    mapsTo: list[Annotated[str, Field(pattern=RULE_ID)]] | None = Field(default=None, max_length=6)


class ValidationCounts(_Flat):
    blocker: int = Field(ge=0)
    major: int = Field(ge=0)
    minor: int = Field(ge=0)
    notEvaluated: int = Field(ge=0)


class ValidationImage(_Flat):
    width: int | None = None
    height: int | None = None
    bytes: int | None = None
    format: str | None = Field(default=None, max_length=10)


class ValidateChannelSpecResponse(_Flat):
    schemaVersion: Literal[1]
    channelId: str = Field(pattern=CHANNEL_ID)
    catalogVersion: int = Field(ge=1)
    packVerified: bool
    summary: Literal["pass", "fail_blocker", "fail_major", "warnings"]
    counts: ValidationCounts
    image: ValidationImage | None = None
    results: list[ChannelCheckResult] = Field(max_length=40)
    adviceLabelKey: str | None = Field(default=None, max_length=80)


class ChannelCatalogEntry(_Flat):
    channelId: str
    labelKey: str
    group: str
    width: int
    height: int
    ratio: str
    generationMode: Literal["generate", "cutout_on_white", "real_photo_only"]
    overlaysAllowed: bool
    maxFileKb: int | None = None
    verified: bool
    confidence: Literal["Official", "Official-edu", "Secondary", "UNVERIFIED"] | None = None
    uploadGuideKey: str | None = None
    apiPublishable: bool | None = None


class ChannelCatalogView(_Flat):
    catalogVersion: int
    channels: list[ChannelCatalogEntry]
