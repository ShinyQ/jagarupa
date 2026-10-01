"""Tenancy models (data-model.md). No tier field anywhere (constitution v2.0.0)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

Role = Literal["owner"]
Permission = Literal[
    "runs.start",
    "runs.cancel",
    "settings.update",
    "library.read",
    "library.write",
    "brand.read",
    "brand.write",
]
Locale = Literal["id", "en"]
Plan = Literal["free", "demo", "eval"]

# FR-014: the owner is the only role.
ROLE_PERMISSIONS: dict[str, tuple[Permission, ...]] = {
    "owner": (
        "runs.start",
        "runs.cancel",
        "settings.update",
        "library.read",
        "library.write",
        "brand.read",
        "brand.write",
    ),
}


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class TenantSettings(CamelModel):
    image_engine_default: str = "gpt-image-2"
    image_engines_allowed: list[str] = Field(default_factory=lambda: ["gpt-image-2"], min_length=1)
    # Fallback consent (feature 005, FR-011); None means the platform default (true).
    image_auto_fallback: bool | None = None
    # Default UI language (constitution XII: English); generated copy stays Bahasa-first.
    locale: Locale = "en"


class Tenant(CamelModel):
    tenant_id: str
    display_name: str = Field(min_length=1, max_length=80)
    plan: Plan = "free"
    status: Literal["active", "suspended"] = "active"
    demo: bool = False
    settings: TenantSettings = Field(default_factory=TenantSettings)
    created_at: str = ""
    updated_at: str = ""
    created_by: str = ""

    def to_doc(self) -> dict:
        doc = self.model_dump(by_alias=True)
        doc.update({"id": self.tenant_id, "type": "tenant"})
        return doc

    def public(self) -> dict:
        return self.model_dump(
            by_alias=True,
            include={"tenant_id", "display_name", "plan", "status", "demo", "settings"},
        )


class Membership(CamelModel):
    tenant_id: str
    user_id: str
    email: str = ""
    roles: list[Role] = Field(default_factory=lambda: ["owner"])
    status: Literal["active", "removed"] = "active"
    created_at: str = ""
    updated_at: str = ""

    @property
    def doc_id(self) -> str:
        return f"m-{self.user_id}"

    def to_doc(self) -> dict:
        doc = self.model_dump(by_alias=True)
        doc.update({"id": self.doc_id, "type": "membership"})
        return doc


class User(CamelModel):
    user_id: str
    provider: Literal["entra", "demo", "password"]
    issuer: str
    subject: str
    email: str = ""
    email_verified: bool = False
    display_name: str = ""
    tenant_id: str | None = None
    provisioned_tenant_id: str | None = None
    # argon2id PHC string; only for `provider == "password"` (seeded accounts, FR-005a).
    password_hash: str | None = None
    created_at: str = ""
    last_sign_in_at: str = ""

    def to_doc(self) -> dict:
        doc = self.model_dump(by_alias=True)
        doc.update({"id": self.user_id, "type": "user"})
        return doc


def strip_system(doc: dict) -> dict:
    return {k: v for k, v in doc.items() if not k.startswith("_") and k not in {"id", "type"}}
