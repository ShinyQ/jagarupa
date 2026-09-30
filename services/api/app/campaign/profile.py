"""Campaign profile (feature 006, constitution III: rules as data).

One profile for every tenant, read from `config/campaign_profile.yaml` and merged with the resolved
brand rubric: `refine.max_loops` may lower `loopCap`, never raise it above the config or 2.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.campaign.models import CampaignBrief

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"
PROFILE_PATH = CONFIG_DIR / "campaign_profile.yaml"
CATALOG_PATH = CONFIG_DIR / "brief_catalog.yaml"

LOOP_CAP_MAX = 2
N_MAX = 4
QUALITIES = ("low", "medium")
LANGUAGES = ("id", "en")
_REQUIRED_KEYS = (
    "profileVersion",
    "loopCap",
    "nDefault",
    "draftQuality",
    "finalQuality",
    "productRequired",
    "maxProducts",
    "languages",
    "copyLimits",
    "pickTimeoutS",
    "activeDeadlineS",
    "draftDeadlineS",
    "briefFields",
)
_COPY_LIMIT_KEYS = ("captionWords", "exclamations", "hashtagsMax")


@dataclass(frozen=True)
class CampaignProfile:
    loop_cap: int
    n_default: int
    draft_quality: str
    final_quality: str
    product_required: bool
    max_products: int
    languages: tuple[str, ...]
    copy_limits: dict[str, int]
    pick_timeout_s: int
    active_deadline_s: int
    draft_deadline_s: int
    brief_fields_visible: tuple[str, ...]
    brief_fields_required: tuple[str, ...]
    profile_version: int
    max_active_runs: int = 1

    def snapshot(self, *, n_chosen: int | None = None, n_reason: str | None = None) -> dict:
        """camelCase snapshot stored in the run doc `campaign.profile` (data-model section 1)."""
        out: dict[str, Any] = {
            "loopCap": self.loop_cap,
            "nDefault": self.n_default,
            "draftQuality": self.draft_quality,
            "finalQuality": self.final_quality,
            "productRequired": self.product_required,
            "maxProducts": self.max_products,
            "languages": list(self.languages),
            "copyLimits": dict(self.copy_limits),
            "pickTimeoutS": self.pick_timeout_s,
            "activeDeadlineS": self.active_deadline_s,
            "draftDeadlineS": self.draft_deadline_s,
            "profileVersion": self.profile_version,
        }
        if n_chosen is not None:
            out["nChosen"] = n_chosen
        if n_reason is not None:
            out["nReason"] = n_reason
        return out


def _read_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: expected a mapping")
    return data


def _positive_int(config: dict[str, Any], key: str) -> int:
    value = config[key]
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"campaign_profile.yaml: {key} must be a positive integer")
    return value


def _validate(config: dict[str, Any]) -> None:
    missing = [key for key in _REQUIRED_KEYS if key not in config]
    if missing:
        raise ValueError(f"campaign_profile.yaml: missing {', '.join(missing)}")
    for key in (
        "profileVersion",
        "maxProducts",
        "pickTimeoutS",
        "activeDeadlineS",
        "draftDeadlineS",
    ):
        _positive_int(config, key)
    if "maxActiveRuns" in config:
        _positive_int(config, "maxActiveRuns")
    if not 1 <= _positive_int(config, "loopCap") <= LOOP_CAP_MAX:
        raise ValueError(f"campaign_profile.yaml: loopCap must be 1 to {LOOP_CAP_MAX}")
    if not 1 <= _positive_int(config, "nDefault") <= N_MAX:
        raise ValueError(f"campaign_profile.yaml: nDefault must be 1 to {N_MAX}")
    for key in ("draftQuality", "finalQuality"):
        if config[key] not in QUALITIES:
            raise ValueError(f"campaign_profile.yaml: {key} must be one of {QUALITIES}")
    if not isinstance(config["productRequired"], bool):
        raise ValueError("campaign_profile.yaml: productRequired must be a boolean")
    languages = config["languages"]
    if (
        not isinstance(languages, list)
        or not languages
        or any(lang not in LANGUAGES for lang in languages)
    ):
        raise ValueError(f"campaign_profile.yaml: languages must be a subset of {LANGUAGES}")
    limits = config["copyLimits"]
    if not isinstance(limits, dict) or any(
        not isinstance(limits.get(key), int) or limits[key] < 0 for key in _COPY_LIMIT_KEYS
    ):
        raise ValueError(f"campaign_profile.yaml: copyLimits needs {', '.join(_COPY_LIMIT_KEYS)}")
    fields = config["briefFields"]
    visible = fields.get("visible") if isinstance(fields, dict) else None
    required = fields.get("required") if isinstance(fields, dict) else None
    if not isinstance(visible, list) or not isinstance(required, list):
        raise ValueError("campaign_profile.yaml: briefFields needs visible and required lists")
    known = set(CampaignBrief.model_fields)
    unknown = sorted(set(visible) - known)
    if unknown:
        raise ValueError(f"campaign_profile.yaml: unknown brief fields {unknown}")
    if not set(required) <= set(visible):
        raise ValueError("campaign_profile.yaml: required brief fields must be visible")


def load_profile_config(path: Path | str | None = None) -> dict[str, Any]:
    """Raw validated profile config (camelCase keys)."""
    if path is None:
        return dict(_default_profile_config())
    config = _read_yaml(Path(path))
    _validate(config)
    return config


@lru_cache
def _default_profile_config() -> dict[str, Any]:
    config = _read_yaml(PROFILE_PATH)
    _validate(config)
    return config


def _rubric_max_loops(rubric: dict[str, Any] | None) -> int | None:
    if not rubric:
        return None
    refine = rubric.get("refine")
    value = refine.get("max_loops") if isinstance(refine, dict) else None
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def resolve_profile(
    rubric: dict[str, Any] | None, config: dict[str, Any] | None = None
) -> CampaignProfile:
    """Merge the profile config with the resolved rubric. The loop cap is the lowest of the config,
    the rubric `refine.max_loops` and 2, and at least 1 (contract `loopCap` minimum)."""
    if config is None:
        config = load_profile_config()
    else:
        _validate(config)
    loop_cap = min(int(config["loopCap"]), LOOP_CAP_MAX)
    rubric_loops = _rubric_max_loops(rubric)
    if rubric_loops is not None:
        loop_cap = max(1, min(loop_cap, rubric_loops))
    fields = config["briefFields"]
    return CampaignProfile(
        loop_cap=loop_cap,
        n_default=int(config["nDefault"]),
        draft_quality=str(config["draftQuality"]),
        final_quality=str(config["finalQuality"]),
        product_required=bool(config["productRequired"]),
        max_products=int(config["maxProducts"]),
        languages=tuple(config["languages"]),
        copy_limits={key: int(config["copyLimits"][key]) for key in _COPY_LIMIT_KEYS},
        pick_timeout_s=int(config["pickTimeoutS"]),
        active_deadline_s=int(config["activeDeadlineS"]),
        draft_deadline_s=int(config["draftDeadlineS"]),
        brief_fields_visible=tuple(fields["visible"]),
        brief_fields_required=tuple(fields["required"]),
        profile_version=int(config["profileVersion"]),
        max_active_runs=int(config.get("maxActiveRuns", 1)),
    )


@lru_cache
def load_brief_catalog() -> dict[str, Any]:
    """Goals, occasions (with date windows), promo types and field limits."""
    data = _read_yaml(CATALOG_PATH)
    for key in ("goals", "occasions", "promoTypes", "fieldLimits"):
        if key not in data:
            raise ValueError(f"brief_catalog.yaml: missing {key}")
    return data
