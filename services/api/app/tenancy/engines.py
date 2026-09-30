"""Platform image engine catalog (`config/image_engines.yaml`, constitution IX, FR-025)."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import Settings
from app.core.errors import JrError
from app.tenancy.models import TenantSettings


class EngineSpec(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    label_key: str = Field(alias="labelKey")
    preview: bool = False
    default: bool = False


class EngineCatalog:
    def __init__(self, engines: list[EngineSpec], settings: Settings) -> None:
        enabled = set(settings.enabled_image_models)
        self._allow_preview = settings.image_allow_preview_models
        self.engines = [e for e in engines if not enabled or e.id in enabled]
        self._by_id = {e.id: e for e in self.engines}
        self.default_engine = (
            settings.image_model_default
            if settings.image_model_default in self._by_id
            else next((e.id for e in self.engines if e.default), "gpt-image-2")
        )
        self._default_allowed = [
            e for e in settings.allowed_image_models_umkm if self.is_usable(e)
        ] or [self.default_engine]

    @classmethod
    def load(cls, path: Path, settings: Settings) -> EngineCatalog:
        with path.open(encoding="utf-8") as handle:
            raw = yaml.safe_load(handle)
        return cls([EngineSpec.model_validate(item) for item in raw["engines"]], settings)

    def is_usable(self, engine_id: str) -> bool:
        spec = self._by_id.get(engine_id)
        return spec is not None and (self._allow_preview or not spec.preview)

    def default_settings(self, locale: str = "id") -> TenantSettings:
        allowed = list(self._default_allowed)
        if self.default_engine not in allowed:
            allowed.insert(0, self.default_engine)
        return TenantSettings(
            image_engine_default=self.default_engine,
            image_engines_allowed=allowed,
            locale=locale,  # type: ignore[arg-type]
        )

    def validate(self, settings: TenantSettings) -> None:
        for engine in settings.image_engines_allowed:
            spec = self._by_id.get(engine)
            if spec is None:
                raise JrError(
                    "ENGINE_NOT_ALLOWED", details={"engine": engine, "reason": "not_in_catalog"}
                )
            if spec.preview and not self._allow_preview:
                raise JrError(
                    "ENGINE_NOT_ALLOWED", details={"engine": engine, "reason": "preview_disabled"}
                )
        if settings.image_engine_default not in settings.image_engines_allowed:
            raise JrError(
                "ENGINE_NOT_ALLOWED",
                details={"engine": settings.image_engine_default, "reason": "default_not_allowed"},
            )

    def listing(self, settings: TenantSettings) -> list[dict]:
        return [
            {
                "id": e.id,
                "labelKey": e.label_key,
                "preview": e.preview,
                "allowed": e.id in settings.image_engines_allowed and self.is_usable(e.id),
                "isDefault": e.id == settings.image_engine_default,
            }
            for e in self.engines
            if self.is_usable(e.id) or e.id in settings.image_engines_allowed
        ]
