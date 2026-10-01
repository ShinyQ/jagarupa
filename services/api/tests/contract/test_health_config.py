"""T011: the three health config files validate against health-config.v1 and carry the FR-035
eval targets and the agreed defaults."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from app.core.config import SERVICE_ROOT, Settings
from app.health.config import CONFIG_SCHEMA, HealthConfig, validator_for

CONFIG = SERVICE_ROOT / "config"


@pytest.mark.parametrize(
    ("file", "definition"),
    [
        ("health_metrics.yaml", "HealthMetrics"),
        ("value_model.yaml", "ValueModel"),
        ("ops_budget.yaml", "OpsBudget"),
    ],
)
def test_config_validates(file, definition):
    data = yaml.safe_load((CONFIG / file).read_text(encoding="utf-8"))
    errors = list(validator_for(CONFIG_SCHEMA, definition).iter_errors(data))
    assert not errors, errors[0].message


def test_values():
    config = HealthConfig.from_settings(Settings(_env_file=None))
    m = config.metrics
    assert m.eval_targets == {
        "firstPass": 0.5,
        "final": 0.9,
        "avgLoopsMax": 1.8,
        "rubricMin": 80,
        "mustRefuse": 1.0,
        "safetyMax": 0,
        "kappaMin": 0.6,
        "rawAgreementMin": 0.8,
        "abWinMin": 0.6,
        "latencyP50MaxMs": 60000,
    }
    assert config.definitions_version == "health-1"
    assert m.fidelity_rule_ids == {"SLP-C09", "PROD-01", "PROD-02", "MKT-ALL-04", "MKT-SHP-04"}
    assert (m.default_days, m.max_days, m.presets, m.timezone) == (
        30,
        90,
        [7, 30, 90],
        "Asia/Jakarta",
    )
    assert (m.tenant_ttl, m.operator_ttl, m.refresh_min_seconds, m.cache_entries) == (
        300,
        900,
        30,
        512,
    )
    assert (m.small_n, m.max_docs, m.overrun_pct) == (5, 20000, 20)
    assert config.value.version == "value-1" and config.value.verified is False
    assert config.value.baseline_idr_per_asset == 35000
    assert config.budget.name == "budget-jr-dev" and config.budget.monthly_usd == 150
    assert config.budget.thresholds == (50, 80, 100) and config.budget.tenants == {}


def test_invalid_config_refuses_startup(tmp_path: Path):
    bad = tmp_path / "value_model.yaml"
    bad.write_text("version: v\nverified: false\n", encoding="utf-8")
    with pytest.raises(ValueError, match="value_model.yaml"):
        HealthConfig.load(CONFIG / "health_metrics.yaml", bad, CONFIG / "ops_budget.yaml")


def test_validate_script_passes_on_shipped_config(capsys):
    from scripts.validate_health_config import main

    assert main([]) == 0
    assert capsys.readouterr().out.startswith("ok health-1")


def test_validate_script_names_failing_file(tmp_path: Path, capsys):
    from scripts.validate_health_config import main

    for name in ("health_metrics.yaml", "ops_budget.yaml"):
        (tmp_path / name).write_text((CONFIG / name).read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "value_model.yaml").write_text("version: v\nverified: false\n", encoding="utf-8")
    assert main([], config_dir=tmp_path) == 1
    err = capsys.readouterr().err
    assert "value_model.yaml" in err
    assert "health_metrics.yaml" not in err and "ops_budget.yaml" not in err
