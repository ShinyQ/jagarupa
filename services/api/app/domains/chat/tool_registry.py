"""Single source of truth for tool bindings available to declarative agents.

YAML agent definitions reference tools by name via ``bindings: [{ name: <key> }]``.
The ``AgentFactory`` resolves each binding by looking up its callable here.

To add a new tool:
    1. Define the ``@tool``-decorated function in ``app/domains/chat/tools.py``.
    2. Import and register it in ``TOOL_REGISTRY`` below.
    3. Reference it from a YAML agent file.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .tools import (
    calculator,
    estimate_effort,
    explain_with_math,
    generate_decision_matrix,
    generate_mermaid_erd,
    generate_mermaid_flowchart,
    generate_mermaid_gantt,
    generate_mermaid_mindmap,
    generate_mermaid_pie,
    generate_mermaid_sequence,
    generate_mermaid_state_diagram,
    generate_mermaid_xychart,
    generate_raci_matrix,
    generate_risk_matrix,
    generate_swot,
    generate_user_stories,
    get_datetime,
    get_weather,
    render_json,
    search_uploaded_thread_files,
)

TOOL_REGISTRY: dict[str, Callable[..., Any]] = {
    "calculator": calculator,
    "estimate_effort": estimate_effort,
    "explain_with_math": explain_with_math,
    "generate_decision_matrix": generate_decision_matrix,
    "generate_mermaid_erd": generate_mermaid_erd,
    "generate_mermaid_flowchart": generate_mermaid_flowchart,
    "generate_mermaid_gantt": generate_mermaid_gantt,
    "generate_mermaid_mindmap": generate_mermaid_mindmap,
    "generate_mermaid_pie": generate_mermaid_pie,
    "generate_mermaid_sequence": generate_mermaid_sequence,
    "generate_mermaid_state_diagram": generate_mermaid_state_diagram,
    "generate_mermaid_xychart": generate_mermaid_xychart,
    "generate_raci_matrix": generate_raci_matrix,
    "generate_risk_matrix": generate_risk_matrix,
    "generate_swot": generate_swot,
    "generate_user_stories": generate_user_stories,
    "get_datetime": get_datetime,
    "get_weather": get_weather,
    "render_json": render_json,
    "search_uploaded_thread_files": search_uploaded_thread_files,
}
