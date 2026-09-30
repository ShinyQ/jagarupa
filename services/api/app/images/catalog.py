"""Engine catalog (FR-001 to FR-006, FR-012, FR-013, FR-060, research R3).

Configuration (`config/image_engines.yaml`, `config/image_parity.yaml`) plus the 002 app settings
give, per engine: the offering (single allowlist `IMAGE_MODELS_ALLOWED_UMKM`, `*` = every enabled
engine, preview gate, parity-hidden engines removed), availability (`not_deployed` when missing
from `IMAGE_MODELS_ENABLED`, `no_quota` when its rpm is 0) and the capabilities of the deployment.
Unknown engine ids in settings fail fast at startup. There is no tier field.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import Settings
from app.core.errors import JrError
from app.images.capabilities import ImageCapabilities
from app.tenancy.models import TenantSettings

Availability = Literal["available", "not_deployed", "no_quota"]


class BuiltinFilter(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    status: Literal["yes", "no", "unverified"]
    verified_at: str | None = Field(default=None, alias="verifiedAt")
    evidence: str | None = None


class EngineConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    id: str
    aliases: list[str] = Field(default_factory=list)
    provider: Literal["aoai", "bfl", "mai"]
    endpoint_kind: Literal["aoai", "bfl", "mai"] = Field(alias="endpointKind")
    resource: Literal["eus2", "eus"]
    region: Literal["eastus2", "eastus"]
    model: str
    version: str
    deployment_default: str = Field(alias="deploymentDefault")
    preview: bool = False
    label_key: str = Field(alias="labelKey")
    speed_badge: Literal["fast", "standard", "slow"] = Field(alias="speedBadge")
    capability_badges: list[str] = Field(default_factory=list, alias="capabilityBadges")
    offered_by_default: bool = Field(default=False, alias="offeredByDefault")
    credit_multiplier: float = Field(gt=0, alias="creditMultiplier")
    rpm_default: int = Field(ge=0, alias="rpmDefault")
    concurrency: int = Field(default=2, ge=1, le=8)
    quality_map: dict[str, str] = Field(alias="qualityMap")
    builtin_filter: BuiltinFilter = Field(alias="builtinFilter")
    request_style: dict[str, Any] = Field(default_factory=dict, alias="requestStyle")
    capabilities: dict[str, Any]


class ParityEngine(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    status: Literal["measured", "below_bar", "unmeasured"] = "unmeasured"
    hidden: bool = False
    p50_ms: int | None = Field(default=None, alias="p50Ms")
    p95_ms: int | None = Field(default=None, alias="p95Ms")
    guardian_pass_rate: float | None = Field(default=None, alias="guardianPassRate")
    measured_prices: dict[str, float] | None = Field(default=None, alias="measuredPrices")


class ParityConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    report_id: str = Field(default="none", alias="reportId")
    measured_at: str | None = Field(default=None, alias="measuredAt")
    engines: dict[str, ParityEngine] = Field(default_factory=dict)

    def evaluate(self, default_engine: str, max_gap_points: float = 20, max_p50_ms: int = 60000):
        """Apply the bar (FR-060): Guardian pass rate more than 20 points below the default
        engine, or p50 above 60 s, marks an engine `below_bar` and hides it for every tenant."""
        base = self.engines.get(default_engine)
        base_rate = base.guardian_pass_rate if base else None
        for engine_id, entry in self.engines.items():
            if engine_id == default_engine or entry.status == "unmeasured":
                continue
            slow = entry.p50_ms is not None and entry.p50_ms > max_p50_ms
            gap = (
                base_rate is not None
                and entry.guardian_pass_rate is not None
                and base_rate - entry.guardian_pass_rate > max_gap_points
            )
            if slow or gap:
                entry.status = "below_bar"
            if entry.status == "below_bar":
                entry.hidden = True
        return self


def load_yaml(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _csv(value: str) -> list[str]:
    return [item.strip() for item in (value or "").split(",") if item.strip()]


def parse_map(value: str) -> dict[str, str]:
    """JSON object (002 azd outputs) or `id=value,id=value`."""
    value = (value or "").strip()
    if not value:
        return {}
    if value.startswith("{"):
        return {str(k): str(v) for k, v in json.loads(value).items()}
    out: dict[str, str] = {}
    for item in _csv(value):
        key, _, val = item.partition("=")
        if not _:
            raise ValueError(f"invalid map entry {item!r}")
        out[key.strip()] = val.strip()
    return out


class ImageCatalog:
    """Platform catalog: one for every tenant, plus the active tenant's flags."""

    def __init__(
        self, engines: list[EngineConfig], parity: ParityConfig, settings: Settings
    ) -> None:
        self.settings = settings
        self.engines = {e.id: e for e in engines}
        self._alias = {e.id.lower(): e.id for e in engines}
        for e in engines:
            for alias in e.aliases:
                self._alias[alias.lower()] = e.id

        # `platform.yaml images.autoFallbackDefault`, set by the composition root.
        self.auto_fallback_default = True
        self.allow_preview = settings.image_allow_preview_models
        self.auto_fallback_platform = settings.image_auto_fallback
        self.enabled = self._ids(_csv(settings.image_models_enabled), "IMAGE_MODELS_ENABLED")
        raw_allowed = _csv(settings.image_models_allowed_umkm)
        self.allowlist = (
            list(self.enabled)
            if raw_allowed == ["*"]
            else self._ids(raw_allowed, "IMAGE_MODELS_ALLOWED_UMKM")
        )
        self.platform_default = self._ids([settings.image_model_default], "IMAGE_MODEL_DEFAULT")[0]
        self.fallback_order = self._ids(
            _csv(settings.image_model_fallback_order), "IMAGE_MODEL_FALLBACK_ORDER"
        )
        self.deployments = self._keyed(parse_map(settings.image_deployments), "IMAGE_DEPLOYMENTS")
        self.endpoints = self._keyed(parse_map(settings.image_endpoints), "IMAGE_ENDPOINTS")
        rpm = self._keyed(parse_map(settings.image_rate_limits_rpm), "IMAGE_RATE_LIMITS_RPM")
        self.rpm = {k: int(float(v)) for k, v in rpm.items()}
        self.parity = parity.evaluate(self.platform_default)
        for engine_id in parity.engines:
            if engine_id not in self.engines:
                raise ValueError(f"image_parity.yaml references unknown engine {engine_id}")

    @classmethod
    def load(cls, settings: Settings) -> ImageCatalog:
        raw = load_yaml(settings.image_engines_path)
        engines = [EngineConfig.model_validate(item) for item in raw["engines"]]
        parity = ParityConfig.model_validate(load_yaml(settings.image_parity_path) or {})
        catalog = cls(engines, parity, settings)
        for engine_id in catalog.engines:
            catalog.capabilities(engine_id)  # validates every capability block at startup
        return catalog

    # Id normalization -------------------------------------------------------------------------

    def normalize(self, engine_id: str) -> str | None:
        return self._alias.get((engine_id or "").strip().lower())

    def _ids(self, values: list[str], setting: str) -> list[str]:
        out: list[str] = []
        for value in values:
            engine_id = self.normalize(value)
            if engine_id is None:
                raise ValueError(f"{setting} references unknown image engine {value!r}")
            if engine_id not in out:
                out.append(engine_id)
        return out

    def _keyed(self, values: dict[str, str], setting: str) -> dict[str, str]:
        return {self._ids([k], setting)[0]: v for k, v in values.items()}

    # Engine facts ---------------------------------------------------------------------------

    def config(self, engine_id: str) -> EngineConfig:
        return self.engines[engine_id]

    def deployment(self, engine_id: str) -> str:
        return self.deployments.get(engine_id) or self.engines[engine_id].deployment_default

    def rate(self, engine_id: str) -> int:
        return self.rpm.get(engine_id, self.engines[engine_id].rpm_default)

    def capabilities(self, engine_id: str) -> ImageCapabilities:
        cfg = self.engines[engine_id]
        return ImageCapabilities.model_validate(
            {
                **cfg.capabilities,
                "v": 1,
                "engineId": cfg.id,
                "provider": cfg.provider,
                "deployment": self.deployment(engine_id),
                "resource": cfg.resource,
                "region": cfg.region,
                "preview": cfg.preview,
                "builtinContentFilter": cfg.builtin_filter.status,
                "rpm": self.rate(engine_id),
            }
        )

    def parity_entry(self, engine_id: str) -> ParityEngine:
        return self.parity.engines.get(engine_id) or ParityEngine()

    def hidden(self, engine_id: str) -> bool:
        return self.parity_entry(engine_id).hidden

    def availability(self, engine_id: str) -> Availability:
        if engine_id not in self.enabled:
            return "not_deployed"
        if self.rate(engine_id) <= 0:
            return "no_quota"
        return "available"

    def offered(self, engine_id: str) -> bool:
        cfg = self.engines.get(engine_id)
        return (
            cfg is not None
            and engine_id in self.allowlist
            and (self.allow_preview or not cfg.preview)
            and not self.hidden(engine_id)
        )

    def selectable(self, engine_id: str) -> bool:
        return self.offered(engine_id) and self.availability(engine_id) == "available"

    def offering(self) -> list[str]:
        return [e for e in self.engines if self.offered(e)]

    def refusal(self, engine_id: str) -> tuple[str, dict[str, Any]] | None:
        """Why an engine cannot be used, as (code, details); None when selectable."""
        cfg = self.engines.get(engine_id)
        if cfg is None:
            return "ENGINE_NOT_ALLOWED", {"engine": engine_id, "reason": "unknown_engine"}
        if cfg.preview and not self.allow_preview:
            return "ENGINE_NOT_ALLOWED", {"engine": engine_id, "reason": "preview_disabled"}
        if self.hidden(engine_id):
            return "ENGINE_NOT_ALLOWED", {"engine": engine_id, "reason": "parity_hidden"}
        if engine_id not in self.allowlist:
            return "ENGINE_NOT_ALLOWED", {"engine": engine_id, "reason": "not_offered"}
        availability = self.availability(engine_id)
        if availability != "available":
            return "ENGINE_UNAVAILABLE", {"engine": engine_id, "availability": availability}
        return None

    # Tenant settings (001 fields + imageAutoFallback) -----------------------------------------

    def default_settings(self, locale: str = "id") -> TenantSettings:
        allowed = [e for e in self.allowlist if self.selectable(e)] or [self.platform_default]
        if self.platform_default not in allowed:
            allowed.insert(0, self.platform_default)
        return TenantSettings(
            image_engine_default=self.platform_default,
            image_engines_allowed=allowed,
            image_auto_fallback=self.auto_fallback_default,
            locale=locale,  # type: ignore[arg-type]
        )

    def normalized_allowed(self, settings: TenantSettings) -> list[str]:
        out: list[str] = []
        for value in settings.image_engines_allowed:
            engine_id = self.normalize(value)
            if engine_id and engine_id not in out:
                out.append(engine_id)
        return out

    def effective_default(self, settings: TenantSettings) -> str:
        stored = self.normalize(settings.image_engine_default)
        if stored and self.selectable(stored) and stored in self.normalized_allowed(settings):
            return stored
        return self.platform_default

    def settings_notice(self, settings: TenantSettings) -> str | None:
        stored = self.normalize(settings.image_engine_default)
        if not stored or not self.selectable(stored):
            return "engine_default_unavailable"
        if any(not self.offered(e) for e in self.normalized_allowed(settings)) or any(
            self.normalize(v) is None for v in settings.image_engines_allowed
        ):
            return "engine_allowed_unavailable"
        return None

    def validate(self, settings: TenantSettings, changed: set[str]) -> TenantSettings:
        """Owner settings change (FR-012). Only changed engine fields are validated, so stale
        stored values never block an unrelated change (FR-013). Returns normalized settings."""
        if "imageEnginesAllowed" in changed:
            allowed: list[str] = []
            for value in settings.image_engines_allowed:
                engine_id = self.normalize(value)
                if engine_id is None:
                    raise JrError(
                        "ENGINE_NOT_ALLOWED", details={"engine": value, "reason": "unknown_engine"}
                    )
                refusal = self.refusal(engine_id)
                if refusal is not None and refusal[0] == "ENGINE_NOT_ALLOWED":
                    raise JrError(refusal[0], details=refusal[1])
                if engine_id not in allowed:
                    allowed.append(engine_id)
            settings.image_engines_allowed = allowed
        if changed & {"imageEngineDefault", "imageEnginesAllowed"}:
            value = settings.image_engine_default
            engine_id = self.normalize(value)
            if engine_id is None:
                raise JrError(
                    "ENGINE_NOT_ALLOWED", details={"engine": value, "reason": "unknown_engine"}
                )
            if engine_id not in self.normalized_allowed(settings):
                raise JrError(
                    "ENGINE_NOT_ALLOWED",
                    details={"engine": engine_id, "reason": "default_not_allowed"},
                )
            refusal = self.refusal(engine_id)
            if refusal is not None:
                raise JrError(refusal[0], details=refusal[1])
            settings.image_engine_default = engine_id
        return settings

    def auto_fallback(self, settings: TenantSettings, policy_default: bool) -> bool:
        value = settings.image_auto_fallback
        return policy_default if value is None else value
