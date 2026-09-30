"""T012: quality policy is data; never `high`."""

from __future__ import annotations

import pytest

from app.images.quality import ImagePolicy, QualityCeilingError
from tests.images.helpers import policy


def test_policy_never_high():
    p = policy()
    for stage in ("draft", "refine", "final", "probe"):
        assert p.resolve(stage) in ("low", "medium")
    assert p.resolve("draft") == "low" and p.resolve("final") == "medium"


def test_high_request_refused():
    with pytest.raises(QualityCeilingError):
        policy().guard("final", "high")
    with pytest.raises(QualityCeilingError):
        policy().guard("draft", "medium")


def test_policy_injected_as_data_and_ceiling_checked():
    raw = policy().model_dump(by_alias=True)
    raw["quality"] = {**raw["quality"], "final": "high"}
    with pytest.raises(ValueError):
        ImagePolicy.model_validate(raw).check()
