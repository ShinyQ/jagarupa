"""Guardian configuration (T013): Slop Detector definition, gate catalog and message map.

Rules as data (constitution III): the definition, gates and message keys are versioned YAML in
`services/api/config/`, validated at load against the frozen schemas in `contracts/guardian/` and
by semantic checks (weights sum to 100, every gate check exists, every threshold ref exists).
Invalid files raise `GUARDIAN_CONFIG_INVALID` at startup. `SlopDefinitionProvider` is the seam 008
uses to serve the definition from the `global/slop-detector` pack instead of the file.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

import yaml
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from app.core.errors import JrError
from app.guardian.models import GateCatalog, SlopDefinition

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

API_ROOT = Path(__file__).resolve().parents[2]
CONFIG = API_ROOT / "config"
CONTRACTS = API_ROOT.parents[1] / "contracts" / "guardian"

SLOP_FILE = CONFIG / "slop_detector.yaml"
GATES_FILE = CONFIG / "guardian_gates.yaml"
MESSAGES_FILE = CONFIG / "guardian_messages.yaml"
CALIBRATION_FILE = CONFIG / "guardian_calibration.yaml"

# Guardian-owned rule ids that are not checks of the definition (data-model section 13).
INTERNAL_RULES: tuple[str, ...] = ("GRD-JUDGE-01", "GRD-OCR-01", "GRD-GATE-01", "GRD-EMB-01")
# Code-decided safety gate and the vision-decided product count gate (rubric gates).
GATE_CHECKS: tuple[str, ...] = ("REG-SAFE-01", "PROD-02")


def invalid(file: Path | str, path: str) -> JrError:
    return JrError("GUARDIAN_CONFIG_INVALID", details={"file": Path(file).name, "path": path})


def read_yaml(path: Path) -> dict[str, Any]:
    try:
        with path.open(encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except (OSError, yaml.YAMLError) as exc:
        raise invalid(path, "<file>") from exc
    if not isinstance(data, dict):
        raise invalid(path, "<root>")
    return data


def _jsonable(value: Any) -> Any:
    """YAML dates and int keys to the JSON types the schemas expect."""
    return json.loads(json.dumps(value, default=str))


def validate_schema(data: dict[str, Any], schema_name: str, file: Path | str) -> None:
    schema_path = CONTRACTS / f"{schema_name}.schema.json"
    if not schema_path.exists():  # contracts not shipped in the api image: pydantic still checks
        return
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    errors = sorted(
        Draft202012Validator(schema).iter_errors(_jsonable(data)), key=lambda e: list(e.path)
    )
    if errors:
        raise invalid(file, "/".join(str(p) for p in errors[0].path) or "<root>")


def check_definition(defn: SlopDefinition, file: Path | str = SLOP_FILE) -> None:
    total = sum(c.weight for c in defn.criteria)
    if total != 100:
        raise invalid(file, "criteria.weight")
    ids = {c.id for c in defn.checks}
    if len(ids) != len(defn.checks):
        raise invalid(file, "checks.id")
    for gate in defn.hard_gates:
        for check_id in gate.checks:
            if check_id not in ids:
                raise invalid(file, f"hard_gates.{gate.id}.checks")
    for criterion in defn.criteria:
        for check_id in criterion.checks:
            if check_id not in ids:
                raise invalid(file, f"criteria.{criterion.id}.checks")


def parse_definition(data: dict[str, Any], file: Path | str = SLOP_FILE) -> SlopDefinition:
    validate_schema(data, "slop-detector.v1", file)
    try:
        defn = SlopDefinition.model_validate(_jsonable(data))
    except ValidationError as exc:
        raise invalid(file, str(exc.errors()[0].get("loc"))) from exc
    check_definition(defn, file)
    return defn


def parse_gates(data: dict[str, Any], file: Path | str = GATES_FILE) -> GateCatalog:
    validate_schema(data, "guardian-gates.v1", file)
    try:
        catalog = GateCatalog.model_validate(_jsonable(data))
    except ValidationError as exc:
        raise invalid(file, str(exc.errors()[0].get("loc"))) from exc
    return catalog


def check_gate_checks(catalog: GateCatalog, defn: SlopDefinition) -> None:
    known = {c.id for c in defn.checks} | set(GATE_CHECKS)
    for gate in catalog.gates:
        for check_id in gate.checks or []:
            if check_id not in known:
                raise invalid(GATES_FILE, f"gates.{gate.id}.checks")


@dataclass(frozen=True)
class MessageSpec:
    params: tuple[str, ...]
    shot_spec_fields: tuple[str, ...]


class MessageMap:
    """Rule id to seller message key (`guardian.rules.<ruleId>.seller`), allowed params and the
    shot spec fields a `regenerate` finding targets."""

    def __init__(self, data: dict[str, Any]) -> None:
        self.version = str(data.get("version") or "0.0.0")
        self.rules: dict[str, MessageSpec] = {
            rule_id: MessageSpec(
                tuple((spec or {}).get("params") or ()),
                tuple((spec or {}).get("shotSpecFields") or ()),
            )
            for rule_id, spec in (data.get("rules") or {}).items()
        }

    @staticmethod
    def key(rule_id: str, variant: str = "seller") -> str:
        return f"guardian.rules.{rule_id}.{variant}"

    def params(self, rule_id: str, values: dict[str, Any]) -> dict[str, Any] | None:
        allowed = self.rules.get(rule_id)
        if allowed is None:
            return None
        out = {k: v for k, v in values.items() if k in allowed.params and v is not None}
        return out or None

    def shot_spec_fields(self, rule_id: str) -> list[str]:
        spec = self.rules.get(rule_id)
        return list(spec.shot_spec_fields) if spec else []


def check_messages(messages: MessageMap, defn: SlopDefinition) -> None:
    for check in defn.checks:
        if check.applies is False:
            continue
        if check.id not in messages.rules:
            raise invalid(MESSAGES_FILE, f"rules.{check.id}")
    for gate in defn.hard_gates:
        if gate.id not in messages.rules:
            raise invalid(MESSAGES_FILE, f"rules.{gate.id}")
    for rule_id in INTERNAL_RULES:
        if rule_id not in messages.rules:
            raise invalid(MESSAGES_FILE, f"rules.{rule_id}")


class SlopDefinitionProvider(Protocol):
    """Seam for 008: a pack-backed provider replaces the file-backed default."""

    async def get(self, ctx: TenantContext) -> SlopDefinition: ...


class FileSlopDefinitionProvider:
    def __init__(self, definition: SlopDefinition) -> None:
        self.definition = definition

    async def get(self, ctx: TenantContext) -> SlopDefinition:
        del ctx
        return self.definition


_provider: SlopDefinitionProvider | None = None


def register_definition_provider(provider: SlopDefinitionProvider | None) -> None:
    """008 registers a pack-backed provider (`global/slop-detector`); None restores the file."""
    global _provider
    _provider = provider


def definition_provider() -> SlopDefinitionProvider:
    return _provider or FileSlopDefinitionProvider(load_definition())


@lru_cache
def load_definition() -> SlopDefinition:
    return parse_definition(read_yaml(SLOP_FILE))


@lru_cache
def load_gates() -> GateCatalog:
    catalog = parse_gates(read_yaml(GATES_FILE))
    check_gate_checks(catalog, load_definition())
    return catalog


@lru_cache
def load_messages() -> MessageMap:
    messages = MessageMap(read_yaml(MESSAGES_FILE))
    check_messages(messages, load_definition())
    return messages
