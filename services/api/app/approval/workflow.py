"""Approval workflow engine (T018, FR-002 to FR-004): states, actions, roles and gates come only
from the frozen `config/approval_workflow.yaml` (equal to
`contracts/approval/approval-state-machine.v1.json`), validated at load. No tier, no per-tenant
setting: one seller policy whose approval is the owner's explicit download, ZIP or share action
(`approve_by_export`, workflowVersion 2).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from app.core.errors import JrError

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "approval_workflow.yaml"
SCHEMA_CANDIDATES = (
    ROOT.parent.parent / "contracts" / "approval" / "approval-workflow.v1.schema.json",
    ROOT / "contracts" / "approval" / "approval-workflow.v1.schema.json",
)


@dataclass(frozen=True)
class Transition:
    action: str
    from_state: str
    to_state: str
    roles: tuple[str, ...]
    comment: str
    comment_max: int | None = None
    requires_chips: bool = False
    gates: tuple[str, ...] = ()
    demo_allowed: bool = False
    trigger: str = "decision"
    methods: tuple[str, ...] = ()


@dataclass(frozen=True)
class Workflow:
    version: int
    states: tuple[str, ...]
    terminal: frozenset[str]
    transitions: tuple[Transition, ...]
    policy_steps: tuple[str, ...]
    _index: dict[tuple[str, str], Transition] = field(default_factory=dict, compare=False)

    def find(self, state: str, action: str) -> Transition | None:
        return self._index.get((state, action))

    def transition(self, state: str, action: str, role: str) -> Transition:
        """The transition for `(state, action, role)` or `APPROVAL_INVALID_TRANSITION`."""
        found = self.find(state, action)
        if found is None or role not in found.roles:
            raise JrError("APPROVAL_INVALID_TRANSITION", details={"state": state, "action": action})
        return found

    def allowed(self, state: str, role: str, *, demo: bool = False) -> list[str]:
        out = []
        for t in self.transitions:
            if t.from_state == state and role in t.roles and (t.demo_allowed or not demo):
                if t.action not in out:
                    out.append(t.action)
        return out

    def is_terminal(self, state: str) -> bool:
        return state in self.terminal


def _schema() -> dict[str, Any] | None:
    for path in SCHEMA_CANDIDATES:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    return None


def parse(data: dict[str, Any]) -> Workflow:
    schema = _schema()
    if schema is not None:
        errors = sorted(Draft202012Validator(schema).iter_errors(data), key=str)
        if errors:
            raise ValueError(f"approval_workflow.yaml invalid: {errors[0].message}")
    transitions = tuple(
        Transition(
            action=t["action"],
            from_state=t["from"],
            to_state=t["to"],
            roles=tuple(t["roles"]),
            comment=t["comment"],
            comment_max=t.get("commentMax"),
            requires_chips=bool(t.get("requiresChips", False)),
            gates=tuple(t.get("gates") or ()),
            demo_allowed=bool(t.get("demoAllowed", False)),
            trigger=str(t.get("trigger") or "decision"),
            methods=tuple(t.get("methods") or ()),
        )
        for t in data["actions"]
    )
    terminal = frozenset(data["terminal"])
    index: dict[tuple[str, str], Transition] = {}
    for t in transitions:
        if t.from_state in terminal:
            raise ValueError(f"terminal state {t.from_state} has an outgoing action")
        if (t.from_state, t.action) in index:
            raise ValueError(f"duplicate transition {t.from_state} {t.action}")
        index[(t.from_state, t.action)] = t
    return Workflow(
        version=int(data["workflowVersion"]),
        states=tuple(data["states"]),
        terminal=terminal,
        transitions=transitions,
        policy_steps=tuple(data["policy"]["steps"]),
        _index=index,
    )


def load_raw() -> dict[str, Any]:
    with CONFIG.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


@lru_cache
def workflow() -> Workflow:
    return parse(load_raw())
