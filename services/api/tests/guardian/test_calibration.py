"""T066 (FR-026, FR-027): calibration precedence (engine > check > default), the uncalibrated
MINOR cap for non-gate code checks, and schema validation of a proposed file (no Azure)."""

from __future__ import annotations

import pytest

from app.core.errors import JrError
from app.guardian.calibration import parse_calibration
from app.guardian.definition import CALIBRATION_FILE, load_definition, read_yaml


def base() -> dict:
    return read_yaml(CALIBRATION_FILE)


def test_engine_override_precedence():
    data = base()
    data["engines"] = {"flux-2-pro": {"checks": {"SLP-C01": {"relMax": 1.4}}}}
    cal = parse_calibration(data, load_definition())
    assert cal.params("SLP-C01")["relMax"] == 1.25
    assert cal.params("SLP-C01", "flux-2-pro") == {"relMax": 1.4, "absMax": 82}
    assert cal.params("SLP-C01", "gpt-image-2")["relMax"] == 1.25


def test_uncalibrated_cap_only_for_non_gate_code_checks():
    cal = parse_calibration(base(), load_definition())
    assert cal.cap("MAJOR", gate_check=False, method="code") == "MINOR"
    assert cal.cap("BLOCKER", gate_check=True, method="code") == "BLOCKER"
    assert cal.cap("MAJOR", gate_check=False, method="vision") == "MAJOR"
    data = base()
    data["status"] = "calibrated"
    assert parse_calibration(data).cap("MAJOR", gate_check=False, method="code") == "MAJOR"


def test_missing_threshold_ref_refused():
    data = base()
    del data["checks"]["SLP-C02"]
    with pytest.raises(JrError) as exc:
        parse_calibration(data, load_definition())
    assert exc.value.code == "GUARDIAN_CONFIG_INVALID"


def test_proposed_file_from_script_validates(tmp_path):
    from scripts.calibrate_guardian import propose

    manifest = {
        "setId": "synthetic",
        "items": [
            {"class": "real", "metrics": {"SLP-C02": {"clipShare": 0.01}}},
            {"class": "real", "metrics": {"SLP-C02": {"clipShare": 0.02}}},
            {"class": "generated", "metrics": {"SLP-C02": {"clipShare": 0.2}}},
            {"class": "generated", "metrics": {"SLP-C02": {"clipShare": 0.3}}},
        ],
    }
    proposed, report = propose(manifest, base(), operator="test")
    parsed = parse_calibration(proposed, load_definition())
    assert parsed.status == "calibrated"
    assert parsed.version != base()["version"]
    assert "SLP-C02" in report["thresholds"]
