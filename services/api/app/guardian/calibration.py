"""Calibration thresholds (T013, data-model section 7).

`guardian_calibration.yaml` (or `GUARDIAN_CALIBRATION_FILE`) holds every threshold by check id,
with optional per-engine overrides. Resolution order: engine override > check value >
definition default. While the file is `uncalibrated`, non-gate code checks are capped at MINOR so
unmeasured thresholds never block a run on their own.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.guardian.definition import (
    CALIBRATION_FILE,
    _jsonable,
    invalid,
    read_yaml,
    validate_schema,
)
from app.guardian.models import CalibrationFile, SlopDefinition

SEVERITY_RANK = {"INFO": 0, "MINOR": 1, "MAJOR": 2, "BLOCKER": 3}


@dataclass(frozen=True)
class Calibration:
    file: CalibrationFile

    @property
    def version(self) -> str:
        return self.file.version

    @property
    def status(self) -> str:
        return self.file.status

    @property
    def calibrated(self) -> bool:
        return self.file.status == "calibrated"

    @property
    def margin(self) -> int:
        return self.file.judge.borderlineMargin

    @property
    def ocr(self) -> dict[str, float]:
        return self.file.ocr.model_dump()

    def params(self, check_id: str, engine_id: str | None = None) -> dict[str, float]:
        """Thresholds for one check: definition defaults are the base file values, engine
        overrides win per parameter."""
        merged: dict[str, float] = dict(self.file.checks.get(check_id) or {})
        engines = self.file.engines or {}
        if engine_id and engine_id in engines:
            merged.update(engines[engine_id].checks.get(check_id) or {})
        return merged

    def cap(self, severity: str, *, gate_check: bool, method: str) -> str:
        """Uncalibrated caps: non-gate code checks at most MINOR (FR-027)."""
        if self.calibrated or gate_check or method != "code":
            return severity
        return "MINOR" if SEVERITY_RANK.get(severity, 0) > SEVERITY_RANK["MINOR"] else severity


def check_references(calibration: CalibrationFile, defn: SlopDefinition, file: Path | str) -> None:
    for check in defn.checks:
        ref = check.threshold_ref
        if ref and ref not in calibration.checks:
            raise invalid(file, f"checks.{ref}")


def parse_calibration(
    data: dict[str, Any], defn: SlopDefinition | None = None, file: Path | str = CALIBRATION_FILE
) -> Calibration:
    validate_schema(data, "guardian-calibration.v1", file)
    try:
        parsed = CalibrationFile.model_validate(_jsonable(data))
    except ValidationError as exc:
        raise invalid(file, str(exc.errors()[0].get("loc"))) from exc
    if defn is not None:
        check_references(parsed, defn, file)
    return Calibration(parsed)


def calibration_path() -> Path:
    override = os.environ.get("GUARDIAN_CALIBRATION_FILE", "").strip()
    if not override:
        return CALIBRATION_FILE
    path = Path(override)
    return path if path.is_absolute() else CALIBRATION_FILE.parent.parent / path


@lru_cache
def load_calibration() -> Calibration:
    from app.guardian.definition import load_definition

    path = calibration_path()
    return parse_calibration(read_yaml(path), load_definition(), path)
