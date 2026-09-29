"""Thin accessor layer over :class:`AgentRegistry`.

The legacy ``create_agent`` helper is kept for backward compatibility and as a
last-resort fallback path when the registry has not been initialized (e.g. in
unit tests or ad-hoc scripts).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from agent_framework import Agent

from .client_factory import create_chat_client, reasoning_options
from .tool_registry import TOOL_REGISTRY

if TYPE_CHECKING:
    from app.core.config import Settings

    from .agent_registry import AgentRegistry


def get_agent(
    registry: AgentRegistry,
    name: str,
    settings: Settings,
    *,
    model: str | None = None,
) -> Agent:
    """Return the registered agent by ``name``.

    If ``model`` is provided, we rebuild the underlying chat client so the
    per-request override takes effect while keeping the agent's instructions,
    tools, and default options intact.
    """
    agent = registry.get(name)

    if model:
        # Build a per-request client using the same provider defaults.
        new_client = create_chat_client(settings, model=model)
        return Agent(
            client=new_client,
            name=agent.name,
            description=agent.description,
            instructions=agent.instructions,
            tools=list(agent.tools) if getattr(agent, "tools", None) else None,
            default_options=reasoning_options(settings),
        )

    return agent


def create_agent(
    settings: Settings,
    *,
    model: str | None = None,
) -> Agent:
    """Legacy fallback: build an agent directly (no registry involved).

    Preserves the original single-agent behavior (all registry tools +
    ``settings.agent_system_prompt``). Prefer :func:`get_agent` in new code.
    """
    client = create_chat_client(settings, model=model)
    return Agent(
        client=client,
        name="AI-ME-Assistant",
        instructions=settings.agent_system_prompt,
        tools=list(TOOL_REGISTRY.values()),
        default_options=reasoning_options(settings),
    )
