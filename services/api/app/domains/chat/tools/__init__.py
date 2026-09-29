"""Agent tools grouped by theme, re-exported flat.

Each ``@tool``-decorated function lives in a themed submodule (``mermaid``,
``calc``, ``tables``, ``misc``, ``search``). ``tool_registry.py`` imports the
flat names from here, so existing ``from .tools import ...`` call sites are
unchanged. To add a tool: define it in the relevant submodule and add it to both
the import list below and ``TOOL_REGISTRY``.
"""

from .calc import calculator, explain_with_math
from .mermaid import (
    generate_mermaid_erd,
    generate_mermaid_flowchart,
    generate_mermaid_gantt,
    generate_mermaid_mindmap,
    generate_mermaid_pie,
    generate_mermaid_sequence,
    generate_mermaid_state_diagram,
    generate_mermaid_xychart,
)
from .misc import get_datetime, get_weather, render_json
from .search import search_uploaded_thread_files
from .tables import (
    estimate_effort,
    generate_decision_matrix,
    generate_raci_matrix,
    generate_risk_matrix,
    generate_swot,
    generate_user_stories,
)

__all__ = [
    "calculator",
    "estimate_effort",
    "explain_with_math",
    "generate_decision_matrix",
    "generate_mermaid_erd",
    "generate_mermaid_flowchart",
    "generate_mermaid_gantt",
    "generate_mermaid_mindmap",
    "generate_mermaid_pie",
    "generate_mermaid_sequence",
    "generate_mermaid_state_diagram",
    "generate_mermaid_xychart",
    "generate_raci_matrix",
    "generate_risk_matrix",
    "generate_swot",
    "generate_user_stories",
    "get_datetime",
    "get_weather",
    "render_json",
    "search_uploaded_thread_files",
]
