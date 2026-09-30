"""Escalation policy (T016, T044, data-model section 10, research R9).

Fixed borderline policy at both stages: no escalation mode, profile value or tier is read. The
final judge (`vision-judge`, Sol at JUDGE_REASONING_EFFORT) runs only when the first pass is
borderline on the brand or slop score, or when a vision-decided hard gate failed. A code
short-circuit (a regenerate gate failed in the code phase) skips every vision phase.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EscalationInput:
    brand_score: int | None
    brand_pass: int
    slop_score: int | None
    slop_pass: int
    vision_gate_failed: bool
    margin: int
    short_circuit: bool = False
    first_pass_ok: bool = True


def borderline(score: int | None, mark: int, margin: int) -> bool:
    return score is not None and abs(score - mark) <= margin


def is_borderline(inp: EscalationInput) -> bool:
    return (
        borderline(inp.brand_score, inp.brand_pass, inp.margin)
        or borderline(inp.slop_score, inp.slop_pass, inp.margin)
        or inp.vision_gate_failed
    )


def should_escalate(inp: EscalationInput) -> bool:
    """True when the final judge must run. A failed first pass is not escalated (the judge
    failure path already capped the verdict); a short-circuit never reaches vision."""
    if inp.short_circuit or not inp.first_pass_ok:
        return False
    return is_borderline(inp)


def resolve_margin(calibration_margin: int | None, setting_margin: int) -> int:
    """Margin from the calibration file, else JUDGE_BORDERLINE_MARGIN (8)."""
    return calibration_margin if calibration_margin is not None else setting_margin
