"""Markdown table / business-artifact tools: user stories, effort estimates,
SWOT, RACI, decision and risk matrices."""

from __future__ import annotations

from typing import Annotated

from agent_framework import tool
from pydantic import Field


def _bullet_cell(items: list[str]) -> str:
    if not items:
        return ""
    return "<br>".join(f"- {str(x)}" for x in items)


@tool
def generate_user_stories(
    feature: Annotated[str, Field(description="Short feature or capability name")],
    personas: Annotated[
        list[str] | None,
        Field(description="Personas to target; defaults to ['user']"),
    ] = None,
) -> str:
    """Generate markdown user stories with acceptance criteria for a feature."""
    personas = personas or ["user"]
    actions = [
        ("view", f"see {feature} information", f"I can stay informed about {feature}"),
        ("create", f"add a new {feature} entry", f"I can capture new {feature} data"),
        ("edit", f"update an existing {feature}", f"I can keep {feature} accurate"),
    ]
    out: list[str] = [f"# User Stories: {feature}", ""]
    for persona in personas:
        out.append(f"### As a {persona}")
        for verb, goal, value in actions:
            out.append(f"- I want to {verb} {goal}, so that {value}.")
        out.append("")
        out.append("**Acceptance criteria:**")
        out.append(f"- [ ] {persona.capitalize()} can {actions[0][0]} {feature} without errors.")
        out.append(f"- [ ] {persona.capitalize()} can {actions[1][0]} {feature} with validation.")
        out.append(
            f"- [ ] {persona.capitalize()} can {actions[2][0]} {feature} and changes persist."
        )
        out.append("")
    return "\n".join(out).rstrip() + "\n"


@tool
def estimate_effort(
    tasks: Annotated[
        list[dict],
        Field(description="Tasks: [{name: str, complexity: 'S'|'M'|'L'|'XL'}]"),
    ],
) -> str:
    """Estimate effort for a list of tasks using T-shirt sizing (Fibonacci days)."""
    size_days = {"S": 1, "M": 3, "L": 8, "XL": 21}
    out = ["| Task | Complexity | Estimate (days) |", "| --- | --- | --- |"]
    total = 0
    for task in tasks:
        name = str(task.get("name", "Unnamed"))
        complexity = str(task.get("complexity", "M")).upper()
        days = size_days.get(complexity, 3)
        total += days
        out.append(f"| {name} | {complexity} | {days} |")
    out.append(f"| **Total** |  | **{total}** |")
    return "\n".join(out)


@tool
def generate_swot(
    strengths: Annotated[list[str], Field(description="Strengths bullets")],
    weaknesses: Annotated[list[str], Field(description="Weaknesses bullets")],
    opportunities: Annotated[list[str], Field(description="Opportunities bullets")],
    threats: Annotated[list[str], Field(description="Threats bullets")],
) -> str:
    """Generate a 2x2 GFM SWOT analysis table."""
    lines = [
        "| Strengths | Weaknesses |",
        "| --- | --- |",
        f"| {_bullet_cell(strengths)} | {_bullet_cell(weaknesses)} |",
        "",
        "| Opportunities | Threats |",
        "| --- | --- |",
        f"| {_bullet_cell(opportunities)} | {_bullet_cell(threats)} |",
    ]
    return "\n".join(lines)


@tool
def generate_raci_matrix(
    tasks: Annotated[list[str], Field(description="Task names (rows)")],
    roles: Annotated[list[str], Field(description="Role names (columns)")],
    assignments: Annotated[
        list[dict],
        Field(
            description="Assignments: [{task: str, role: str, letter: 'R'|'A'|'C'|'I'}]"
        ),
    ],
) -> str:
    """Generate a GFM RACI matrix table."""
    # Map (task, role) -> list of letters
    grid: dict[tuple[str, str], list[str]] = {}
    for a in assignments:
        key = (str(a.get("task", "")), str(a.get("role", "")))
        letter = str(a.get("letter", "")).upper()
        if letter in {"R", "A", "C", "I"}:
            grid.setdefault(key, []).append(letter)
    header = "| Task | " + " | ".join(roles) + " |"
    sep = "| --- |" + " --- |" * len(roles)
    lines = [header, sep]
    for task in tasks:
        cells = ["/".join(grid.get((task, role), [])) for role in roles]
        lines.append(f"| {task} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


@tool
def generate_decision_matrix(
    options: Annotated[list[str], Field(description="Option names (rows)")],
    criteria: Annotated[
        list[dict],
        Field(description="Criteria: [{name: str, weight: float}]"),
    ],
    scores: Annotated[
        list[dict],
        Field(description="Scores: [{option: str, criterion: str, score: float}]"),
    ],
) -> str:
    """Generate a weighted decision matrix table; bolds the winning option row."""
    score_lookup: dict[tuple[str, str], float] = {}
    for s in scores:
        score_lookup[(str(s.get("option", "")), str(s.get("criterion", "")))] = float(
            s.get("score", 0) or 0
        )
    header_parts = ["Option"]
    for c in criteria:
        header_parts.append(f"{c.get('name', '')} (w:{c.get('weight', 0)})")
    header_parts.append("Weighted Total")
    header = "| " + " | ".join(header_parts) + " |"
    sep = "| " + " | ".join(["---"] * len(header_parts)) + " |"
    totals: dict[str, float] = {}
    rows: list[tuple[str, list[str], float]] = []
    for opt in options:
        cells: list[str] = []
        total = 0.0
        for c in criteria:
            cname = str(c.get("name", ""))
            weight = float(c.get("weight", 0) or 0)
            sc = score_lookup.get((opt, cname), 0.0)
            total += sc * weight
            cells.append(f"{sc:g}")
        totals[opt] = total
        rows.append((opt, cells, total))
    winner = max(totals, key=lambda k: totals[k]) if totals else None
    lines = [header, sep]
    for opt, cells, total in rows:
        display = f"**{opt}**" if opt == winner else opt
        lines.append(f"| {display} | " + " | ".join(cells) + f" | {total:g} |")
    return "\n".join(lines)


@tool
def generate_risk_matrix(
    risks: Annotated[
        list[dict],
        Field(
            description=(
                "Risks: [{name: str, likelihood: 1-5, impact: 1-5, mitigation: str}]"
            )
        ),
    ],
) -> str:
    """Generate a GFM risk matrix table sorted by likelihood*impact descending."""
    rows = []
    for r in risks:
        name = str(r.get("name", ""))
        likelihood = int(r.get("likelihood", 0) or 0)
        impact = int(r.get("impact", 0) or 0)
        mitigation = str(r.get("mitigation", ""))
        rows.append((name, likelihood, impact, likelihood * impact, mitigation))
    # Sort: score desc, impact desc, name asc
    rows.sort(key=lambda t: (-t[3], -t[2], t[0]))
    lines = [
        "| Risk | Likelihood | Impact | Score | Mitigation |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, likelihood, impact, score, mitigation in rows:
        lines.append(f"| {name} | {likelihood} | {impact} | {score} | {mitigation} |")
    return "\n".join(lines)
