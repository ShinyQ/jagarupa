"""Validate the brand health configuration (feature 013, T094, quickstart step 2).

Checks `config/health_metrics.yaml`, `config/value_model.yaml` and `config/ops_budget.yaml` against
health-config.v1 through `app.health.config` (the same loader that refuses api startup). Runs
without Azure; exits non-zero naming the failing file.
Usage: `uv run python -m scripts.validate_health_config` (from services/api).
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

from app.core.config import SERVICE_ROOT
from app.health.config import HealthConfig, _validated

CONFIG = SERVICE_ROOT / "config"


FILES = (
    ("health_metrics.yaml", "HealthMetrics"),
    ("value_model.yaml", "ValueModel"),
    ("ops_budget.yaml", "OpsBudget"),
)


def main(argv: list[str] | None = None, config_dir: Path = CONFIG) -> int:
    del argv
    failed = False
    for name, definition in FILES:
        path = config_dir / name
        try:
            _validated(path, definition)
        except (OSError, yaml.YAMLError, ValueError) as exc:
            failed = True
            print(f"error {path}: {exc}", file=sys.stderr)
    if failed:
        return 1
    config = HealthConfig.load(*(config_dir / name for name, _ in FILES))
    print(
        f"ok {config.definitions_version}, {config.value.version}, {config.budget.version} "
        f"({', '.join(name for name, _ in FILES)})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
