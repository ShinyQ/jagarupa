"""Response and request schemas for /api/v1 (contracts/openapi.yaml)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Locale = Literal["id", "en"]


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    version: str | None = None


class TenantSettingsOut(BaseModel):
    imageEngineDefault: str
    imageEnginesAllowed: list[str] = Field(min_length=1)
    locale: Locale


class TenantSettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"minProperties": 1})

    imageEngineDefault: str | None = None
    imageEnginesAllowed: list[str] | None = Field(default=None, min_length=1)
    locale: Locale | None = None

    def changes(self) -> dict:
        return self.model_dump(exclude_none=True)


class TenantOut(BaseModel):
    tenantId: str
    displayName: str
    plan: Literal["free", "demo"]
    status: Literal["active", "suspended"]
    demo: bool
    settings: TenantSettingsOut


class MeResponse(BaseModel):
    userId: str
    displayName: str
    email: str | None = None
    demo: bool
    activeTenant: TenantOut
    roles: list[Literal["owner"]]
    permissions: list[Literal["runs.start", "runs.cancel", "settings.update"]] = []


class IdentityResolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: Literal["entra", "demo"]
    issuer: str = Field(min_length=1, max_length=512)
    subject: str = Field(min_length=1, max_length=256)
    email: str = Field(max_length=320)
    emailVerified: bool
    displayName: str = Field(max_length=200)


class IdentityResolveResponse(BaseModel):
    userId: str
    activeTenantId: str | None = Field(description="null means no access")
    provisioned: bool = Field(description="true when an allowlisted seller tenant was created now")


class DemoRefusal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    method: Literal["POST", "PUT", "PATCH", "DELETE"]
    path: str = Field(max_length=200)


class ImageEngine(BaseModel):
    id: str
    labelKey: str
    preview: bool
    allowed: bool
    isDefault: bool


class ImageEngineList(BaseModel):
    items: list[ImageEngine]


class CreditEntry(BaseModel):
    entryType: Literal["grant", "reserve", "settle", "refund", "adjust"]
    amount: int
    runId: str | None = None
    reason: str = ""
    createdAt: str


class CreditSummary(BaseModel):
    available: int = Field(ge=0)
    reserved: int = Field(ge=0)
    recent: list[CreditEntry] = Field(max_length=20)
