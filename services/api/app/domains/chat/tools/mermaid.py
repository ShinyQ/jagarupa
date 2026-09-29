"""Mermaid diagram generation tools (flowchart, sequence, ERD, gantt, pie,
xychart, mindmap, state diagram)."""

from __future__ import annotations

import re
from typing import Annotated

from agent_framework import tool
from pydantic import Field


def _mermaid_label(text: str) -> str:
    """Quote labels containing characters that confuse mermaid parsers."""
    if re.search(r"[^A-Za-z0-9_ ]", text):
        escaped = text.replace('"', "'")
        return f'"{escaped}"'
    return text


def _node_id(index: int, prefix: str = "N") -> str:
    return f"{prefix}{index}"


@tool
def generate_mermaid_flowchart(
    process_name: Annotated[str, Field(description="Name/title of the process")],
    steps: Annotated[list[str], Field(description="Ordered list of step labels")],
    decisions: Annotated[
        list[str] | None,
        Field(
            description=(
                "Optional list of decision labels rendered as diamonds with "
                "Yes/No branches"
            )
        ),
    ] = None,
) -> str:
    """Generate a fenced mermaid flowchart (TD) for a named process."""
    lines: list[str] = ["```mermaid", f"%% {process_name}", "flowchart TD"]
    node_ids: list[str] = []
    for i, step in enumerate(steps):
        nid = _node_id(i, "S")
        node_ids.append(nid)
        lines.append(f"    {nid}[{_mermaid_label(step)}]")
    for i in range(len(node_ids) - 1):
        lines.append(f"    {node_ids[i]} --> {node_ids[i + 1]}")
    if decisions:
        anchor = node_ids[-1] if node_ids else None
        for j, decision in enumerate(decisions):
            did = _node_id(j, "D")
            lines.append(f"    {did}{{{_mermaid_label(decision)}}}")
            if anchor:
                lines.append(f"    {anchor} --> {did}")
            lines.append(f"    {did} -->|Yes| {did}_yes[Proceed]")
            lines.append(f"    {did} -->|No| {did}_no[Stop]")
            anchor = f"{did}_yes"
    lines.append("```")
    return "\n".join(lines)


@tool
def generate_mermaid_sequence(
    title: Annotated[str, Field(description="Sequence diagram title")],
    actors: Annotated[list[str], Field(description="Participant names in order")],
    interactions: Annotated[
        list[dict],
        Field(description="List of {from, to, message} dicts describing messages"),
    ],
) -> str:
    """Generate a fenced mermaid sequenceDiagram."""
    lines: list[str] = ["```mermaid", f"%% {title}", "sequenceDiagram"]
    for actor in actors:
        lines.append(f"    participant {_mermaid_label(actor)}")
    for item in interactions:
        src = _mermaid_label(str(item.get("from", "?")))
        dst = _mermaid_label(str(item.get("to", "?")))
        msg = str(item.get("message", "")).replace("\n", " ")
        lines.append(f"    {src}->>{dst}: {msg}")
    lines.append("```")
    return "\n".join(lines)


@tool
def generate_mermaid_erd(
    entities: Annotated[
        list[dict],
        Field(description="Entities: [{name, fields: [{name, type, key?}]}]"),
    ],
    relationships: Annotated[
        list[dict],
        Field(
            description=(
                "Relationships: [{from, to, cardinality: "
                "one-to-many|one-to-one|many-to-many, label?}]"
            )
        ),
    ],
) -> str:
    """Generate a fenced mermaid erDiagram for data models."""
    cardinality_map = {
        "one-to-many": "||--o{",
        "one-to-one": "||--||",
        "many-to-many": "}o--o{",
        "many-to-one": "}o--||",
    }
    lines: list[str] = ["```mermaid", "erDiagram"]
    for entity in entities:
        name = str(entity.get("name", "Entity")).replace(" ", "_")
        lines.append(f"    {name} {{")
        for field in entity.get("fields", []) or []:
            fname = str(field.get("name", "field"))
            ftype = str(field.get("type", "string"))
            key = field.get("key")
            suffix = f" {key}" if key else ""
            lines.append(f"        {ftype} {fname}{suffix}")
        lines.append("    }")
    for rel in relationships:
        src = str(rel.get("from", "A")).replace(" ", "_")
        dst = str(rel.get("to", "B")).replace(" ", "_")
        arrow = cardinality_map.get(str(rel.get("cardinality", "one-to-many")), "||--o{")
        label = str(rel.get("label", "relates")).replace('"', "'")
        lines.append(f'    {src} {arrow} {dst} : "{label}"')
    lines.append("```")
    return "\n".join(lines)


@tool
def generate_mermaid_gantt(
    title: Annotated[str, Field(description="Gantt chart title")],
    tasks: Annotated[
        list[dict],
        Field(
            description=(
                "Tasks: [{name: str, start: 'YYYY-MM-DD', duration: '5d'|'2w', "
                "deps: [task_name, ...] | None}]"
            )
        ),
    ],
) -> str:
    """Generate a fenced mermaid gantt chart from a list of tasks."""
    lines: list[str] = [
        "```mermaid",
        "gantt",
        f"    title {title}",
        "    dateFormat YYYY-MM-DD",
        "    section Plan",
    ]
    name_to_id: dict[str, str] = {}
    # First pass: assign ids
    for i, task in enumerate(tasks):
        name_to_id[str(task.get("name", f"Task {i}"))] = f"t{i}"
    for i, task in enumerate(tasks):
        name = str(task.get("name", f"Task {i}"))
        tid = f"t{i}"
        duration = str(task.get("duration", "1d"))
        deps = task.get("deps") or []
        dep_ids = [name_to_id[d] for d in deps if d in name_to_id]
        label = name.replace(":", "-")
        if dep_ids:
            after = " ".join(f"after {d}" for d in dep_ids)
            lines.append(f"    {label} :{tid}, {after}, {duration}")
        else:
            start = str(task.get("start", "2024-01-01"))
            lines.append(f"    {label} :{tid}, {start}, {duration}")
    lines.append("```")
    return "\n".join(lines)


@tool
def generate_mermaid_pie(
    title: Annotated[str, Field(description="Pie chart title")],
    slices: Annotated[
        list[dict],
        Field(description="Slices: [{label: str, value: number}]"),
    ],
) -> str:
    """Generate a fenced mermaid pie chart."""
    if not slices:
        return "Error: slices must not be empty"
    lines: list[str] = ["```mermaid", "pie showData", f"    title {title}"]
    for s in slices:
        label = str(s.get("label", "slice")).replace('"', "'")
        value = s.get("value", 0)
        lines.append(f'    "{label}" : {value}')
    lines.append("```")
    return "\n".join(lines)


@tool
def generate_mermaid_xychart(
    title: Annotated[str, Field(description="XY chart title")],
    categories: Annotated[list[str], Field(description="X-axis category labels")],
    series: Annotated[
        list[dict],
        Field(
            description=(
                "Series: [{label: str, data: [float, ...]}]. "
                "len(data) must equal len(categories)."
            )
        ),
    ],
) -> str:
    """Generate a fenced mermaid xychart-beta (bar for first series, line for rest)."""
    if not series:
        return "Error: series must not be empty"
    quoted_cats = ", ".join(f'"{str(c)}"' for c in categories)
    first_label = str(series[0].get("label", "Value")).replace('"', "'")
    lines: list[str] = [
        "# mermaid v11 xychart-beta",
        "```mermaid",
        "xychart-beta",
        f'    title "{title}"',
        f"    x-axis [{quoted_cats}]",
        f'    y-axis "{first_label}"',
    ]
    for i, s in enumerate(series):
        data = s.get("data", []) or []
        data_str = ", ".join(str(v) for v in data)
        kind = "bar" if i == 0 else "line"
        lines.append(f"    {kind} [{data_str}]")
    lines.append("```")
    return "\n".join(lines)


def _render_mindmap_branches(branches: list, depth: int, out: list[str]) -> None:
    indent = "  " * depth
    for item in branches:
        if isinstance(item, str):
            out.append(f"{indent}{item}")
        elif isinstance(item, dict):
            label = str(item.get("label", ""))
            out.append(f"{indent}{label}")
            children = item.get("children") or []
            if children:
                _render_mindmap_branches(children, depth + 1, out)


@tool
def generate_mermaid_mindmap(
    root: Annotated[str, Field(description="Root node label")],
    branches: Annotated[
        list,
        Field(
            description=(
                "Nested branches. Each item is either a string (leaf) or "
                "{label: str, children: [...]}."
            )
        ),
    ],
) -> str:
    """Generate a fenced mermaid mindmap from a nested branches structure."""
    lines: list[str] = ["```mermaid", "mindmap", f"  root(({root}))"]
    _render_mindmap_branches(branches, 2, lines)
    lines.append("```")
    return "\n".join(lines)


@tool
def generate_mermaid_state_diagram(
    title: Annotated[str, Field(description="State diagram title")],
    states: Annotated[
        list[str],
        Field(description="State names (use '[*]' for start/end sentinel)"),
    ],
    transitions: Annotated[
        list[dict],
        Field(description="Transitions: [{from: str, to: str, label?: str}]"),
    ],
) -> str:
    """Generate a fenced mermaid stateDiagram-v2 for a workflow FSM."""
    lines: list[str] = ["```mermaid", "stateDiagram-v2", f"    title: {title}"]
    for state in states:
        if state == "[*]":
            continue
        lines.append(f"    {state}")
    for t in transitions:
        src = str(t.get("from", "[*]"))
        dst = str(t.get("to", "[*]"))
        label = t.get("label")
        if label:
            lines.append(f"    {src} --> {dst} : {label}")
        else:
            lines.append(f"    {src} --> {dst}")
    lines.append("```")
    return "\n".join(lines)
