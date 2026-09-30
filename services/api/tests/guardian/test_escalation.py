"""T016 (research R9): borderline escalation truth table at both stages; clear pass and clear
fail are not escalated; vision gate failures escalate; a code short-circuit never reaches vision;
the margin comes from the calibration file, else JUDGE_BORDERLINE_MARGIN."""

from __future__ import annotations

import pytest

from app.guardian.vision.escalation import EscalationInput, resolve_margin, should_escalate


def inp(brand=None, slop=90, gate=False, short=False, ok=True, margin=8):
    return EscalationInput(
        brand_score=brand,
        brand_pass=75,
        slop_score=slop,
        slop_pass=75,
        vision_gate_failed=gate,
        margin=margin,
        short_circuit=short,
        first_pass_ok=ok,
    )


@pytest.mark.parametrize(
    ("brand", "slop", "expected"),
    [
        (None, 95, False),  # clear pass
        (None, 30, False),  # clear fail
        (95, 95, False),
        (40, 20, False),
        (67, 95, True),  # brand at the lower band edge
        (83, 95, True),  # brand at the upper band edge
        (66, 95, False),
        (84, 95, False),
        (None, 70, True),  # slop borderline
        (None, 83, True),
        (None, 84, False),
    ],
)
def test_borderline_bands(brand, slop, expected):
    assert should_escalate(inp(brand, slop)) is expected


def test_vision_gate_failure_escalates():
    assert should_escalate(inp(None, 99, gate=True))


def test_short_circuit_and_failed_first_pass_never_escalate():
    assert not should_escalate(inp(75, 75, gate=True, short=True))
    assert not should_escalate(inp(75, 75, ok=False))


def test_margin_resolution():
    assert resolve_margin(5, 8) == 5
    assert resolve_margin(None, 8) == 8
    assert should_escalate(inp(None, 80, margin=5))
    assert not should_escalate(inp(None, 81, margin=5))
