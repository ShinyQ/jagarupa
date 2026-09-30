"""Image engine settings from the catalog and flags. Mirror of the lambdas in infra/main.bicep."""

from __future__ import annotations

import json
from dataclasses import dataclass

from jrhooks import CONTRACTS_DIR


def load_catalog() -> dict:
    return json.loads((CONTRACTS_DIR / "image-engines.json").read_text())


def _flag(values: dict[str, str], key: str, default: str) -> bool:
    return (values.get(key) or default).strip().lower() == "true"


def flag_defaults() -> dict[str, str]:
    schema = json.loads((CONTRACTS_DIR / "environment.schema.json").read_text())
    return {
        k: p["default"] for k, p in schema["properties"].items() if k.startswith("JR_DEPLOY_IMAGE_") and "default" in p
    }


@dataclass(frozen=True)
class EngineSettings:
    enabled: list[str]
    deployments: dict[str, str]
    endpoints: dict[str, str]
    rate_limits: dict[str, int]
    fallback_order: list[str]
    allowed_umkm: list[str]
    capacities: dict[str, int]

    def as_app_settings(self) -> dict[str, str]:
        compact = {"separators": (",", ":")}
        return {
            "IMAGE_MODELS_ENABLED": ",".join(self.enabled),
            "IMAGE_DEPLOYMENTS": json.dumps(self.deployments, **compact),
            "IMAGE_ENDPOINTS": json.dumps(self.endpoints, **compact),
            "IMAGE_RATE_LIMITS_RPM": json.dumps(self.rate_limits, **compact),
            "IMAGE_MODEL_FALLBACK_ORDER": ",".join(self.fallback_order),
            "IMAGE_MODELS_ALLOWED_UMKM": ",".join(self.allowed_umkm),
        }


def compute(
    values: dict[str, str],
    endpoints_by_kind: dict[str, str] | None = None,
    catalog: dict | None = None,
) -> EngineSettings:
    catalog = catalog or load_catalog()
    defaults = flag_defaults()
    endpoints_by_kind = endpoints_by_kind or {}
    allow_preview = _flag(values, "JR_IMAGE_ALLOW_PREVIEW", "false")

    enabled = [
        e
        for e in catalog["engines"]
        if e["flag"] == "always" or _flag(values, e["flag"], defaults.get(e["flag"], "false"))
    ]
    ids = [e["engineId"] for e in enabled]
    usable = {e["engineId"] for e in enabled if allow_preview or not e["preview"]}
    capacities = {}
    for e in enabled:
        param = e.get("capacityParam") or ""
        raw = values.get(param) if param else None
        capacities[e["deployment"]] = int(raw) if raw else int(e["capacity"])
    return EngineSettings(
        enabled=ids,
        deployments={e["engineId"]: e["deployment"] for e in enabled},
        endpoints={e["engineId"]: endpoints_by_kind.get(e["endpointKind"], "") for e in enabled},
        rate_limits={e["engineId"]: int(e["rpm"]) for e in enabled},
        fallback_order=[i for i in catalog["fallbackOrder"] if i in usable],
        allowed_umkm=[i for i in catalog["allowedUmkm"] if i in usable],
        capacities=capacities,
    )
