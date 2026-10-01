"""Exhaustive transition table (T019, FR-003): every (state, action, role) is accepted exactly
when the frozen state machine lists it; terminal states have no outgoing action."""

from __future__ import annotations

import itertools
import json
from pathlib import Path

import pytest

from app.approval.workflow import workflow
from app.core.errors import JrError

FROZEN = json.loads(
    (
        Path(__file__).resolve().parents[4] / "contracts/approval/approval-state-machine.v1.json"
    ).read_text(encoding="utf-8")
)
STATES = FROZEN["states"]
ACTIONS = [
    "withdraw",
    "approve_by_export",
    "seller_approve",
    "seller_revise",
    "superseded",
    "submit",
    "confirm",
]
ROLES = ["owner", "system", "marketing", "compliance"]
LISTED = {(t["from"], t["action"], r): t["to"] for t in FROZEN["actions"] for r in t["roles"]}


@pytest.mark.parametrize(
    ("state", "action", "role"), list(itertools.product(STATES, ACTIONS, ROLES))
)
def test_transition_table(state, action, role):
    flow = workflow()
    key = (state, action, role)
    if key in LISTED:
        assert flow.transition(state, action, role).to_state == LISTED[key]
    else:
        with pytest.raises(JrError) as err:
            flow.transition(state, action, role)
        assert err.value.code == "APPROVAL_INVALID_TRANSITION"


def test_terminal_states_have_no_outgoing_action():
    flow = workflow()
    for state in FROZEN["terminal"]:
        assert flow.allowed(state, "owner") == [] and flow.allowed(state, "system") == []
