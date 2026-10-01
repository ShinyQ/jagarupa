"""Health configuration loader (T013, research R3, R12, R13).

Loads `config/{health_metrics,value_model,ops_budget}.yaml`, validates each file against the health
config schema and exposes typed views. Invalid files refuse startup (definitions are data). The
api image is built from `services/api` only, so the frozen schemas are vendored next to this module
(`app/health/contracts/`); `tests/contract/test_health_contracts.py` keeps them identical to
`contracts/health/`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

SCHEMA_DIR = Path(__file__).with_name("contracts")
CONFIG_SCHEMA = SCHEMA_DIR / "health-config.v1.schema.json"
SNAPSHOT_SCHEMA = SCHEMA_DIR / "health-snapshot.v1.schema.json"
EVAL_SCHEMA = SCHEMA_DIR / "eval-summary.v1.schema.json"


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def schema_registry() -> Registry:
    resources = []
    for path in (CONFIG_SCHEMA, SNAPSHOT_SCHEMA, EVAL_SCHEMA):
        doc = load_json(path)
        resource = Resource.from_contents(doc)
        resources.append((doc["$id"], resource))
        resources.append((path.name, resource))
    return Registry().with_resources(resources)


@lru_cache(maxsize=64)
def validator_for(schema_path: Path, definition: str | None = None) -> Draft202012Validator:
    """Validator for a whole schema or one of its `$defs`, resolving sibling schema refs."""
    doc = load_json(schema_path)
    schema: dict[str, Any] = (
        {"$ref": f"{doc['$id']}#/$defs/{definition}"} if definition is not None else doc
    )
    return Draft202012Validator(schema, registry=schema_registry())


def _validated(path: Path, definition: str) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    errors = sorted(validator_for(CONFIG_SCHEMA, definition).iter_errors(data), key=str)
    if errors:
        raise ValueError(f"{Path(path).name} is invalid: {errors[0].message}")
    return data


@dataclass(frozen=True)
class HealthMetricsConfig:
    raw: dict[str, Any]

    @property
    def definitions_version(self) -> str:
        return str(self.raw["definitionsVersion"])

    @property
    def fidelity_rule_ids(self) -> frozenset[str]:
        return frozenset(self.raw["fidelityRuleIds"])

    @property
    def safety_audit_actions(self) -> frozenset[str]:
        return frozenset(self.raw["safetySources"]["auditActions"])

    @property
    def safety_gates(self) -> frozenset[str]:
        return frozenset(self.raw["safetySources"]["guardianGates"])

    @property
    def image_safety_actions(self) -> frozenset[str]:
        return frozenset(self.raw["safetySources"]["imageSafetyActions"])

    @property
    def refusal_actions(self) -> frozenset[str]:
        return frozenset(self.raw["refusalSources"]["auditActions"])

    @property
    def platform_failure_codes(self) -> frozenset[str]:
        return frozenset(self.raw["platformFailureCodes"])

    @property
    def small_n(self) -> int:
        return int(self.raw["smallN"])

    @property
    def default_days(self) -> int:
        return int(self.raw["period"]["defaultDays"])

    @property
    def max_days(self) -> int:
        return int(self.raw["period"]["maxDays"])

    @property
    def presets(self) -> list[int]:
        return [int(v) for v in self.raw["period"]["presets"]]

    @property
    def timezone(self) -> str:
        return str(self.raw["period"]["timezone"])

    @property
    def tenant_ttl(self) -> int:
        return int(self.raw["cache"]["tenantSeconds"])

    @property
    def operator_ttl(self) -> int:
        return int(self.raw["cache"]["operatorSeconds"])

    @property
    def refresh_min_seconds(self) -> int:
        return int(self.raw["cache"]["refreshMinSeconds"])

    @property
    def cache_entries(self) -> int:
        return int(self.raw["cache"]["maxEntries"])

    @property
    def max_docs(self) -> int:
        return int(self.raw["limits"]["maxDocsPerQuery"])

    @property
    def overrun_pct(self) -> float:
        return float(self.raw["estimateOverrunPct"])

    @property
    def eval_targets(self) -> dict[str, float]:
        return dict(self.raw["evalTargets"])

    @property
    def excluded_tenant_ids(self) -> frozenset[str]:
        return frozenset(self.raw.get("excludedTenantIds") or ())


@dataclass(frozen=True)
class ValueModel:
    version: str
    baseline_idr_per_asset: float
    verified: bool
    source_note: str


@dataclass(frozen=True)
class OpsBudget:
    version: str
    name: str
    monthly_usd: float
    thresholds: tuple[int, ...]
    tenants: dict[str, float]


@dataclass(frozen=True)
class HealthConfig:
    metrics: HealthMetricsConfig
    value: ValueModel
    budget: OpsBudget

    @property
    def definitions_version(self) -> str:
        return self.metrics.definitions_version

    @classmethod
    def load(cls, metrics_path: Path, value_path: Path, budget_path: Path) -> HealthConfig:
        metrics = _validated(metrics_path, "HealthMetrics")
        value = _validated(value_path, "ValueModel")
        budget = _validated(budget_path, "OpsBudget")
        platform = budget["platform"]
        return cls(
            metrics=HealthMetricsConfig(metrics),
            value=ValueModel(
                version=str(value["version"]),
                baseline_idr_per_asset=float(value["baselineIdrPerAsset"]),
                verified=bool(value["verified"]),
                source_note=str(value["sourceNote"]),
            ),
            budget=OpsBudget(
                version=str(budget["version"]),
                name=str(platform["name"]),
                monthly_usd=float(platform["monthlyUsd"]),
                thresholds=tuple(int(t) for t in platform["thresholds"]),
                tenants={k: float(v["monthlyUsd"]) for k, v in (budget["tenants"] or {}).items()},
            ),
        )

    @classmethod
    def from_settings(cls, settings: Any) -> HealthConfig:
        return cls.load(
            settings.health_metrics_path, settings.value_model_path, settings.ops_budget_path
        )
