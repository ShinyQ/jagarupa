"""Request bodies of the approval, clearance and notification operations (frozen contracts
`approval-decision.request.v1`, `approval-clearance.request.v1`, openapi.approval.yaml)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

ChipId = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{2,40}$")]
ComposedId = Annotated[str, Field(pattern=r"^ca-[0-9A-Za-z]{10,40}$")]
NotificationId = Annotated[str, Field(pattern=r"^n-[0-9A-Za-z]{10,40}$")]


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DecisionRequest(_Body):
    action: Literal["withdraw", "approve_by_export", "seller_revise"]
    etag: str = Field(max_length=80)
    round: int = Field(ge=0)
    comment: str | None = Field(default=None, max_length=200)
    reasonChips: list[ChipId] | None = Field(default=None, max_length=10)
    note: str | None = Field(default=None, max_length=200)
    acknowledgeSafetyReview: list[ComposedId] | None = Field(default=None, max_length=20)
    method: Literal["download", "zip", "share"] | None = None
    composedAssetIds: list[ComposedId] | None = Field(default=None, max_length=20)


class ClearanceRequest(_Body):
    kind: Literal["confirm"]
    findingFingerprint: str | None = Field(default=None, pattern=r"^[a-f0-9]{16,64}$")
    ruleId: str | None = Field(default=None, pattern=r"^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$")
    reasonId: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9_]{2,40}$")
    reasonText: str | None = Field(default=None, min_length=10, max_length=300)


class MarkReadRequest(_Body):
    ids: list[NotificationId] | None = Field(default=None, max_length=50)
    all: bool | None = None
