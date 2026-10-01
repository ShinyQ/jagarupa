"""azd environment values: load, validate against the contract, redact for logging."""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass, field

import jsonschema

from jrhooks import CONTRACTS_DIR

SECRET_MARKERS = ("KEY", "SECRET", "PASSWORD", "TOKEN", "CONNECTION_STRING")


def is_secret_key(key: str) -> bool:
    upper = key.upper()
    return any(marker in upper for marker in SECRET_MARKERS)


def redact(values: dict[str, str]) -> dict[str, str]:
    return {k: ("***" if is_secret_key(k) and v else v) for k, v in values.items()}


def parse_dotenv(text: str) -> dict[str, str]:
    """Parse `azd env get-values` output (KEY="value" lines)."""
    out: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1].replace('\\"', '"')
        out[key.strip()] = value
    return out


def load_schema() -> dict:
    return json.loads((CONTRACTS_DIR / "environment.schema.json").read_text())


def with_defaults(values: dict[str, str], schema: dict | None = None) -> dict[str, str]:
    schema = schema or load_schema()
    merged = {k: str(p["default"]) for k, p in schema["properties"].items() if "default" in p}
    merged.update({k: v for k, v in values.items() if v != ""})
    return merged


def validate(values: dict[str, str], schema: dict | None = None) -> list[str]:
    """Return human readable validation errors (empty when valid). Empty strings count as unset."""
    schema = schema or load_schema()
    candidate = {k: v for k, v in with_defaults(values, schema).items() if v != ""}
    validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.Draft202012Validator.FORMAT_CHECKER)
    errors = []
    for err in sorted(validator.iter_errors(candidate), key=lambda e: list(e.path)):
        where = ".".join(str(p) for p in err.path) or "(root)"
        shown = "***" if is_secret_key(where) else err.message
        errors.append(f"{where}: {shown}")
    return errors


@dataclass
class Context:
    values: dict[str, str] = field(default_factory=dict)

    def get(self, key: str, default: str = "") -> str:
        return self.values.get(key, default) or default

    def flag(self, key: str, default: bool = False) -> bool:
        raw = self.values.get(key)
        if raw is None or raw == "":
            return default
        return raw.strip().lower() in {"true", "1", "yes"}

    @property
    def env(self) -> dict[str, str]:
        """Mapping view used by extension steps (postprovision.d)."""
        return self.values

    @property
    def env_name(self) -> str:
        return self.get("AZURE_ENV_NAME", "dev")

    @property
    def role_assignments_deployed(self) -> bool:
        """ARM role assignments exist: created by Bicep, or by an Owner with grant-rbac.sh."""
        return self.flag("JR_DEPLOY_ROLE_ASSIGNMENTS", False) or self.flag("JR_RBAC_READY", False)

    @property
    def keys_mode(self) -> bool:
        """JR_AUTH_MODE=keys: dev-only key auth while the Owner RBAC grant is pending (issue #30)."""
        return self.get("JR_AUTH_MODE", "identity").strip().lower() == "keys" and self.env_name == "dev"


def azd_env_values() -> dict[str, str]:
    try:
        out = subprocess.run(
            ["azd", "env", "get-values", "--no-prompt"],
            check=True,
            capture_output=True,
            text=True,
            timeout=60,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    return parse_dotenv(out)


def load() -> Context:
    """azd passes env values to hooks as process variables; fall back to `azd env get-values`."""
    values = azd_env_values()
    for key, value in os.environ.items():
        if key.startswith(("AZURE_", "JR_", "SERVICE_", "IMAGE_", "API_")) or key.endswith("_REASONING_EFFORT"):
            values.setdefault(key, value)
    return Context(with_defaults(values))


def azd_env_set(key: str, value: str) -> None:
    """Persist a value in the azd env without echoing it."""
    subprocess.run(
        ["azd", "env", "set", key, value, "--no-prompt"],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
