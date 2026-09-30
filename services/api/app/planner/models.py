"""Campaign planner contract models (feature 014, contracts/planner/*.schema.json).

Response and request models mirror the frozen schemas with camelCase names and `extra="forbid"`.
Stored `campaign_plan` documents are plain dicts (data-model section 5); `plan_view` turns one into
the `campaign-plan.v1` response. Tenant ids never appear in any of these shapes.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.campaign.models import CampaignBrief

PLAN_ID = r"^pl-[0-9A-Za-z]{10,40}$"
ITEM_ID = r"^pi-[0-9A-Za-z]{10,40}$"
CUSTOM_ID = r"^cm-[0-9A-Za-z]{10,40}$"
RUN_ID = r"^r-[0-9A-Za-z]{10,40}$"
SKU_ID = r"^sku-[0-9A-Za-z]{10,40}$"
ASSET_ID = r"^la-[0-9A-Za-z]{10,40}$"
BRAND_ID = r"^b-[0-9A-Za-z]{10,40}$"
OCCURRENCE_ID = r"^([a-z][a-z0-9_]{2,40}|cm-[0-9A-Za-z]{10,40}):[0-9]{4}-[0-9]{2}-[0-9]{2}$"
MONTH = r"^[0-9]{4}-(0[1-9]|1[0-2])$"
CAL_VERSION = r"^[0-9]{4}\.[0-9]{1,2}\.[0-9]{1,3}$"
RULE_ID = r"^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$"
SLUG = r"^[a-z][a-z0-9_]{2,40}$"
CODE = r"^[A-Z][A-Z0-9_]{2,60}$"

TimeZone = Literal["Asia/Jakarta", "Asia/Makassar", "Asia/Jayapura"]
PlanState = Literal["draft", "active", "completed", "cancelled"]
ItemState = Literal[
    "draft",
    "scheduled",
    "waiting_credits",
    "queued",
    "running",
    "ready",
    "approved",
    "changes_requested",
    "needs_attention",
    "missed",
    "cancelled",
]
Occasion = Literal[
    "none",
    "payday",
    "twin_9_9",
    "twin_10_10",
    "harbolnas_11_11",
    "harbolnas_12_12",
    "ramadan",
    "lebaran",
    "hut_ri_17_agustus",
    "natal",
    "imlek",
    "tahun_baru",
    "local_event",
]
NoticeCode = Literal[
    "MOMENT_DATE_UPDATED",
    "MOMENT_REMOVED",
    "STYLE_REF_DROPPED",
    "SERIES_LOOK_CHANGED",
    "PRESET_FALLBACK",
    "DUPLICATE_MOMENT_PRODUCT",
]

# Item states the seller may still edit (data-model section 5).
EDITABLE_STATES = frozenset({"draft", "scheduled", "waiting_credits", "needs_attention", "missed"})
# States in which no run exists for the current attempt (dispatcher may admit).
UNSTARTED_STATES = frozenset({"draft", "scheduled", "waiting_credits", "needs_attention", "missed"})
STARTED_STATES = frozenset({"queued", "running"})
FINISHED_STATES = frozenset({"ready", "approved", "changes_requested"})

OccurrenceId = Annotated[str, Field(pattern=OCCURRENCE_ID)]
SkuId = Annotated[str, Field(pattern=SKU_ID)]
ItemId = Annotated[str, Field(pattern=ITEM_ID)]
Channel = Annotated[str, Field(pattern=SLUG)]
RuleId = Annotated[str, Field(pattern=RULE_ID)]
AssetId = Annotated[str, Field(pattern=ASSET_ID)]


class _Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


# calendar-view.v1


class OccurrenceView(_Contract):
    occurrenceId: OccurrenceId
    source: Literal["calendar", "custom"]
    momentId: str | None = Field(default=None, pattern=SLUG)
    customMomentId: str | None = Field(default=None, pattern=CUSTOM_ID)
    nameKey: str = Field(max_length=90)
    customName: str | None = Field(default=None, max_length=40)
    kind: Literal[
        "payday", "shopping_day", "religious", "national_day", "new_year", "regional", "custom"
    ]
    date: date | None
    endDate: date | None = None
    windowStart: date | None
    windowEnd: date | None
    leadStart: date | None
    latestStart: date | None
    dateStatus: Literal["set", "unverified", "unset"]
    sourceNote: str | None = Field(default=None, max_length=300)
    hintKey: str | None = Field(default=None, max_length=90)
    occasion: Occasion
    suggestedGoal: Literal["occasion", "promo"] | None = None
    suggestedChannels: list[str] | None = Field(default=None, max_length=8)
    coveredByPlan: bool


class CalendarView(_Contract):
    calendarVersion: str = Field(pattern=CAL_VERSION)
    timeZone: TimeZone
    fromMonth: str = Field(pattern=MONTH)
    months: Literal[1, 3]
    occurrences: list[OccurrenceView] = Field(max_length=200)


# planner-settings.v1


class PlannerSettings(_Contract):
    timeZone: TimeZone = "Asia/Jakarta"
    province: str | None = Field(default=None, pattern=r"^ID-[A-Z]{2}$")
    momentReminders: bool = True
    etag: str | None = Field(default=None, max_length=100)


# custom-moment.v1


class CustomMoment(_Contract):
    customMomentId: str | None = Field(default=None, pattern=CUSTOM_ID)
    name: str = Field(min_length=1, max_length=40)
    date: date
    endDate: date | None = None
    inUse: bool | None = None
    createdAt: str | None = None


class CustomMomentList(_Contract):
    items: list[CustomMoment] = Field(max_length=10)


# plan-estimate.v1


class PlanEstimateItem(_Contract):
    itemId: ItemId
    maxCredits: int = Field(ge=0)
    typicalIdr: int = Field(ge=0)
    typicalUsd: float = Field(ge=0)
    covered: bool
    unavailableReason: str | None = Field(default=None, pattern=CODE)


class PlanEstimate(_Contract):
    estimateKey: str = Field(pattern=r"^[0-9a-f]{16,64}$")
    maxCredits: int = Field(ge=0)
    typicalIdr: int = Field(ge=0)
    typicalUsd: float = Field(ge=0)
    perkiraan: bool
    availableCredits: int = Field(ge=0)
    coveredCount: int = Field(ge=0)
    itemCount: int = Field(ge=0)
    firstItemCredits: int = Field(ge=0)
    expectedMinutes: int | None = Field(default=None, ge=0)
    priceTableVersion: str | None = Field(default=None, max_length=40)
    engineServed: str | None = Field(default=None, max_length=60)
    items: list[PlanEstimateItem] = Field(max_length=24)
    computedAt: str


# series-check.v1


class SeriesMetrics(_Contract):
    presetMatch: float | None = Field(ge=0, le=1)
    paletteSpreadDeltaE: float | None = Field(ge=0)
    brightnessSpread: float | None = Field(ge=0)
    contrastSpread: float | None = Field(ge=0)
    embeddingAvailable: bool


class NearDuplicate(_Contract):
    itemA: ItemId
    itemB: ItemId
    cosine: float | None = Field(default=None, ge=-1, le=1)
    phashDistance: int = Field(ge=0, le=64)


class SeriesCheck(_Contract):
    status: Literal["not_enough_items", "seragam", "kurang_seragam"]
    target: int = Field(ge=0, le=100)
    itemsIncluded: int = Field(ge=0)
    score: int | None = Field(ge=0, le=100)
    metrics: SeriesMetrics
    nearDuplicates: list[NearDuplicate] = Field(max_length=50)
    computedAt: str


# campaign-plan.v1


class Period(_Contract):
    startMonth: str = Field(pattern=MONTH)
    months: int = Field(ge=1, le=3)


class SeriesLook(_Contract):
    presetId: str = Field(pattern=SLUG)
    styleReferenceAssetIds: list[AssetId] = Field(default_factory=list, max_length=2)
    useStorePhotos: bool = False
    imageEngine: str = Field(pattern=r"^[a-z0-9][a-z0-9.-]{2,40}$")
    allowFallback: bool = True


class Window(_Contract):
    start: date
    latestStart: date


class ItemEstimate(_Contract):
    maxCredits: int = Field(ge=0)
    typicalIdr: int = Field(ge=0)
    typicalUsd: float = Field(ge=0)
    perkiraan: bool


class Finding(_Contract):
    ruleId: RuleId
    severity: Literal["BLOCKER", "MAJOR", "MINOR"]
    packVersion: str | None = Field(default=None, pattern=r"^[a-z0-9_./-]+@[0-9]+$")
    fixHintKey: str | None = Field(default=None, max_length=120)


class Attention(_Contract):
    code: str = Field(pattern=CODE)
    ruleId: str | None = Field(default=None, pattern=RULE_ID)
    fixHintKey: str | None = Field(default=None, max_length=120)


class Attempt(_Contract):
    attempt: int = Field(ge=1)
    runId: str = Field(pattern=RUN_ID)
    origin: Literal["plan", "revision", "recreate"]
    admittedAt: str
    outcome: Literal["succeeded", "failed", "cancelled"] | None = None
    reasonCode: str | None = Field(default=None, max_length=60)


class PlanItem(_Contract):
    itemId: ItemId
    occurrenceId: OccurrenceId
    occurrenceDate: date
    dateStatus: Literal["set", "unverified"] | None = None
    productSkuClusterId: SkuId
    channels: list[Channel] = Field(min_length=1, max_length=8)
    brief: CampaignBrief
    startMode: Literal["scheduled", "now"]
    window: Window
    state: ItemState
    estimate: ItemEstimate | None = None
    findings: list[Finding] | None = Field(default=None, max_length=20)
    confirmedMajorRuleIds: list[RuleId] | None = Field(default=None, max_length=10)
    attention: Attention | None = None
    latestRunId: str | None = Field(default=None, pattern=RUN_ID)
    approvalId: str | None = Field(default=None, pattern=r"^ap-[0-9A-Za-z]{10,40}$")
    attempts: list[Attempt] | None = Field(default=None, max_length=20)


class Totals(_Contract):
    creditsSettled: int = Field(ge=0)
    creditsRefunded: int = Field(ge=0)
    idrActual: int = Field(ge=0)
    done: int = Field(ge=0)
    waiting: int = Field(ge=0)
    attention: int = Field(ge=0)
    expectedFinishAt: str | None = None


class Notice(_Contract):
    code: NoticeCode
    at: str
    itemId: str | None = Field(default=None, pattern=ITEM_ID)


class Plan(_Contract):
    planId: str = Field(pattern=PLAN_ID)
    name: str = Field(min_length=1, max_length=60)
    brandId: str = Field(pattern=BRAND_ID)
    state: PlanState
    period: Period
    calendarVersion: str = Field(pattern=CAL_VERSION)
    seriesLook: SeriesLook
    items: list[PlanItem] = Field(min_length=1, max_length=24)
    estimate: PlanEstimate | None = None
    totals: Totals | None = None
    seriesCheckStatus: Literal["not_enough_items", "seragam", "kurang_seragam", "stale"] | None = (
        None
    )
    notices: list[Notice] | None = Field(default=None, max_length=20)
    etag: str = Field(max_length=100)
    confirmedAt: str | None = None
    cancelledAt: str | None = None
    createdAt: str
    updatedAt: str


class PlanList(_Contract):
    items: list[Plan] = Field(max_length=50)


class PlanCreate(_Contract):
    brandId: str = Field(pattern=BRAND_ID)
    name: str | None = Field(default=None, min_length=1, max_length=60)
    period: Period
    occurrenceIds: list[OccurrenceId] = Field(min_length=1, max_length=24)
    productSkuClusterIds: list[SkuId] = Field(min_length=1, max_length=12)
    channels: list[Channel] = Field(min_length=1, max_length=8)
    seriesLook: SeriesLook | None = None


class ItemEdit(_Contract):
    itemId: ItemId
    brief: CampaignBrief | None = None
    channels: list[Channel] | None = Field(default=None, min_length=1, max_length=8)
    startMode: Literal["scheduled", "now"] | None = None
    confirmedMajorRuleIds: list[RuleId] | None = Field(default=None, max_length=10)


class PlanPatch(_Contract):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    seriesLook: SeriesLook | None = None
    addOccurrenceIds: list[OccurrenceId] | None = Field(default=None, max_length=24)
    addProductSkuClusterIds: list[SkuId] | None = Field(default=None, max_length=12)
    removeItemIds: list[ItemId] | None = Field(default=None, max_length=24)
    editItems: list[ItemEdit] | None = Field(default=None, max_length=24)


class ConfirmRequest(_Contract):
    estimateKey: str = Field(pattern=r"^[0-9a-f]{16,64}$")


ITEM_VIEW_KEYS = (
    "itemId",
    "occurrenceId",
    "occurrenceDate",
    "dateStatus",
    "productSkuClusterId",
    "channels",
    "brief",
    "startMode",
    "window",
    "estimate",
    "findings",
    "confirmedMajorRuleIds",
    "attention",
    "latestRunId",
    "approvalId",
    "attempts",
)
PLAN_VIEW_KEYS = (
    "planId",
    "name",
    "brandId",
    "state",
    "period",
    "calendarVersion",
    "seriesLook",
    "estimate",
    "totals",
    "notices",
    "confirmedAt",
    "cancelledAt",
    "createdAt",
    "updatedAt",
)


def item_view(item: dict[str, Any]) -> dict[str, Any]:
    out = {k: item[k] for k in ITEM_VIEW_KEYS if item.get(k) is not None}
    # `admitting` is internal and shown as `scheduled` (data-model section 5).
    state = item.get("state", "draft")
    out["state"] = "scheduled" if state == "admitting" else state
    if out.get("attempts"):
        out["attempts"] = out["attempts"][-20:]
    return out


def plan_view(doc: dict[str, Any], etag: str) -> dict[str, Any]:
    out = {k: doc[k] for k in PLAN_VIEW_KEYS if doc.get(k) is not None}
    out["planId"] = doc["id"]
    out["etag"] = etag
    out["items"] = [item_view(i) for i in doc.get("items", [])]
    check = doc.get("seriesCheck") or {}
    if check.get("status"):
        out["seriesCheckStatus"] = "stale" if doc.get("seriesCheckStale") else check["status"]
    if out.get("notices"):
        out["notices"] = out["notices"][-20:]
    return out
