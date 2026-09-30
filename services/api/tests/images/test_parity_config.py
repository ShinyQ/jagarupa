"""T059: parity config validates against the report summary; the bar hides engines."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from app.images.catalog import ParityConfig, ParityEngine
from tests.images.helpers import catalog

REPO = Path(__file__).resolve().parents[4]
REPORT = json.loads((REPO / "contracts/images/engine-parity-report.v1.schema.json").read_text())


def test_config_matches_report_summary_fields():
    raw = yaml.safe_load((REPO / "services/api/config/image_parity.yaml").read_text())
    ParityConfig.model_validate(raw)
    engine_props = REPORT["properties"]["engines"]["items"]["properties"]
    statuses = set(engine_props["status"]["enum"])
    for entry in raw["engines"].values():
        assert entry["status"] in statuses and isinstance(entry["hidden"], bool)


def test_bar_hides_engine_for_every_tenant():
    parity = ParityConfig(
        engines={
            "gpt-image-2": ParityEngine(status="measured", guardian_pass_rate=80),
            "flux-2-pro": ParityEngine(status="measured", guardian_pass_rate=55),
            "gpt-image-2.5-flare": ParityEngine(status="measured", p50_ms=70000),
        }
    ).evaluate("gpt-image-2")
    assert (
        parity.engines["flux-2-pro"].hidden and parity.engines["flux-2-pro"].status == "below_bar"
    )
    assert parity.engines["gpt-image-2.5-flare"].hidden
    assert not parity.engines["gpt-image-2"].hidden
    cat = catalog()
    cat.parity = parity
    assert "flux-2-pro" not in cat.offering()
