"""Probe scene catalog (FR-057): fixed, text-free and people-free scenes; no free prompt."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

from app.core.errors import JrError


class ProbeScene(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9-]{3,40}$")
    label_key: str = Field(alias="labelKey")
    ratios: list[str]
    prompt: str

    def public(self) -> dict:
        return {"id": self.id, "labelKey": self.label_key, "ratios": self.ratios}


RATIO_TARGETS = {"1:1": (1080, 1080), "4:5": (1080, 1350), "9:16": (1080, 1920)}


class SceneCatalog:
    def __init__(self, scenes: list[ProbeScene]) -> None:
        self.scenes = {s.id: s for s in scenes}

    @classmethod
    def load(cls, path: Path) -> SceneCatalog:
        with path.open(encoding="utf-8") as handle:
            raw = yaml.safe_load(handle)
        scenes = [ProbeScene.model_validate(item) for item in raw["scenes"]]
        for scene in scenes:
            unknown = set(scene.ratios) - set(RATIO_TARGETS)
            if unknown:
                raise ValueError(f"probe scene {scene.id}: unsupported ratios {sorted(unknown)}")
        return cls(scenes)

    def get(self, scene_id: str, ratio: str) -> ProbeScene:
        scene = self.scenes.get(scene_id)
        if scene is None or ratio not in scene.ratios:
            raise JrError("PROBE_SCENE_UNKNOWN", details={"sceneId": scene_id})
        return scene
