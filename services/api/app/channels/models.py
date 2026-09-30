"""Channel pack catalog models (contracts/channels/channel-pack-catalog.v1.schema.json).

Read-only views of `config/channel_packs.yaml`; every value is data, never code (constitution III).
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

GenerationMode = Literal["generate", "cutout_on_white", "real_photo_only"]
Severity = Literal["BLOCKER", "MAJOR", "MINOR", "INFO"]
CheckStatus = Literal["pass", "fail", "not_applicable", "not_evaluated", "delegated"]


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore", populate_by_name=True)


class SafeZone(_Frozen):
    top: int
    bottom: int
    left: int
    right: int

    def as_dict(self) -> dict[str, int]:
        return {"top": self.top, "bottom": self.bottom, "left": self.left, "right": self.right}


class ChannelPack(_Frozen):
    channelId: str
    labelKey: str
    ratio: str
    export: tuple[int, int] | None = None
    genRequest: tuple[int, int] | None = None
    safeZone: SafeZone
    textZones: tuple[str, ...] = ()
    generationMode: GenerationMode
    version: int
    specRef: str
    group: str
    platform: str
    placement: str
    width: int
    height: int
    minWidth: int | None = None
    maxFileKb: int | None = None
    maxMegapixels: float | None = None
    formats: tuple[str, ...]
    backgroundRule: str
    productFillPct: tuple[float, float] | None = None
    overlaysAllowed: bool
    textMaxAreaPct: float
    prohibited: tuple[str, ...] = ()
    aiGenerationAllowed: str
    post: str | None = None
    maxCount: int | None = None
    apiPublishable: bool = True
    platformCrops: tuple[str, ...] = ()
    legalMinPx: int | None = None
    headlineMinPx: int | None = None
    logoWidthPct: tuple[float, float] | None = None
    layoutClass: str
    uploadGuideKey: str | None = None
    sources: str = ""
    confidence: str
    verified: bool
    checkedAt: str

    @property
    def size(self) -> tuple[int, int]:
        return (self.width, self.height)

    @property
    def ratio_value(self) -> float:
        a, b = self.ratio.split(":")
        return float(a) / float(b)

    def field(self, name: str) -> Any:
        return getattr(self, name, None)


class Activation(_Frozen):
    kind: Literal["always", "pack_field", "group", "listing"]
    field: str | None = None
    values: tuple[str, ...] = ()


class SeverityOverride(_Frozen):
    field: str
    equals: str
    severity: Literal["BLOCKER", "MAJOR", "MINOR"]


class CheckDef(_Frozen):
    ruleId: str
    titleId: str
    titleEn: str
    sellerKey: str
    consoleKey: str
    fixKey: str
    severity: Literal["BLOCKER", "MAJOR", "MINOR"]
    severityOverrides: tuple[SeverityOverride, ...] = ()
    method: Literal["code", "vision", "code_vision"]
    activation: Activation
    params: dict[str, Any] = Field(default_factory=dict)
    visionInstruction: str | None = None
    fix: Literal["post", "regenerate", "input", "none"]
    target: Literal["composer", "art_director", "user", "none"]
    mapsTo: tuple[str, ...] = ()
    verified: bool = False

    def severity_for(self, pack: ChannelPack) -> str:
        for rule in self.severityOverrides:
            if str(pack.field(rule.field)) == rule.equals:
                return rule.severity
        return self.severity

    def active_for(self, pack: ChannelPack) -> bool:
        act = self.activation
        if act.kind == "always":
            return True
        if act.kind == "listing":
            return False
        if act.kind == "group":
            return pack.group in act.values
        value = pack.field(act.field or "")
        if not act.values:
            return bool(value)
        if isinstance(value, bool):
            return ("true" if value else "false") in act.values
        if isinstance(value, (list, tuple)):
            return any(str(v) in act.values for v in value)
        return str(value) in act.values


class PackGroup(_Frozen):
    groupId: str
    version: int
    channelIds: tuple[str, ...]


class OpenItem(_Frozen):
    id: int
    what: str
    where: str
    channelIds: tuple[str, ...]
    status: Literal["open", "confirmed"]


class CheckResult(BaseModel):
    """One `channel-check.v1` result."""

    model_config = ConfigDict(extra="forbid")

    ruleId: str
    status: CheckStatus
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
    messageKey: str
    params: dict[str, str | int | float | bool] | None = None
    expected: str | None = None
    actual: str | None = None
    region: list[float] | None = None
    visionInstruction: str | None = None
    verified: bool
    mapsTo: list[str] | None = None

    def dump(self) -> dict[str, Any]:
        return self.model_dump(exclude_none=True)
