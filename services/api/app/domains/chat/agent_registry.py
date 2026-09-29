"""Registry that loads declarative YAML agent definitions at startup.

Each ``*.yaml`` file under ``settings.agents_dir`` is parsed as a Microsoft
Agent Framework ``kind: Prompt`` definition. The framework's ``AgentFactory``
handles schema validation, option parsing, and tool binding resolution.

We pre-create the chat client via our own ``client_factory`` (which knows about
Bedrock, Cognitive Services URL rewrites, and centralized ``Settings``) and
hand it to ``AgentFactory(client=..., bindings=TOOL_REGISTRY)`` — so the
framework never instantiates clients itself.

If the agents directory is missing or empty, a built-in ``default`` agent is
seeded from ``settings.agent_system_prompt`` plus every tool in
``TOOL_REGISTRY`` so legacy behavior is preserved.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml
from agent_framework import Agent
from agent_framework_declarative import AgentFactory

from .client_factory import (
    apply_reasoning_options,
    create_chat_client,
    reasoning_options,
)
from .schemas import AgentSummary
from .tool_registry import TOOL_REGISTRY

if TYPE_CHECKING:
    from app.core.config import Settings

logger = logging.getLogger(__name__)


# Framework provider names → our client_factory provider keys.
_FRAMEWORK_TO_FACTORY_PROVIDER: dict[str, str] = {
    "AzureOpenAI": "azure-openai",
    "AzureOpenAI.Chat": "azure-openai",
    "AzureOpenAI.Responses": "azure-openai",
    "OpenAI": "openai",
    "OpenAI.Chat": "openai",
    "OpenAI.Responses": "openai",
    "Foundry": "azure-foundry",
    "Foundry.Chat": "azure-foundry",
    "Anthropic": "anthropic",
    "Anthropic.Chat": "anthropic",
    "Bedrock": "bedrock",
    "Bedrock.Chat": "bedrock",
}


def spec_from_doc(doc: dict[str, Any]) -> dict[str, Any]:
    """Turn a flat Cosmos agent document into a ``kind: Prompt`` spec dict.

    Expands ``tools: ["calculator", ...]`` into the framework's verbose binding
    blocks and adds a ``model`` block when provider/model are present. Raises
    ``ValueError`` if any tool name is not in ``TOOL_REGISTRY``.
    """
    tool_names = list(doc.get("tools") or [])
    unknown = [name for name in tool_names if name not in TOOL_REGISTRY]
    if unknown:
        raise ValueError(f"Unknown tool(s): {', '.join(unknown)}")

    spec: dict[str, Any] = {
        "kind": "Prompt",
        "name": doc.get("name"),
        "displayName": doc.get("displayName"),
        "description": doc.get("description"),
        "instructions": doc.get("instructions") or "",
        "tools": [
            {
                "kind": "function",
                "name": name,
                "bindings": [{"name": name}],
            }
            for name in tool_names
        ],
    }

    provider = doc.get("provider")
    model = doc.get("model")
    if provider or model:
        spec["model"] = {"provider": provider, "id": model}

    return spec


def _map_provider(framework_provider: str | None) -> str | None:
    """Translate a framework provider string into our factory key.

    Returns ``None`` when no provider was specified — caller should fall back
    to ``settings.default_provider``.
    """
    if not framework_provider:
        return None
    if framework_provider in _FRAMEWORK_TO_FACTORY_PROVIDER:
        return _FRAMEWORK_TO_FACTORY_PROVIDER[framework_provider]
    # Allow users to pass our own keys directly.
    return framework_provider


class AgentRegistry:
    """Loads and caches Agent instances for the lifetime of the app."""

    def __init__(self) -> None:
        self._agents: dict[str, Agent] = {}
        self._summaries: dict[str, AgentSummary] = {}

    def load_from_dir(
        self,
        directory: Path,
        settings: Settings,
        *,
        only: set[str] | None = None,
    ) -> None:
        """Load ``*.yaml`` agent files in ``directory``.

        When ``only`` is given, just those agent names are loaded (used to load
        the built-in ``default`` when the rest live in Cosmos). If the directory
        does not exist, is empty, or every file fails to load, a fallback
        built-in ``default`` agent is seeded.
        """
        self._agents.clear()
        self._summaries.clear()

        yaml_files: list[Path] = []
        if directory.exists() and directory.is_dir():
            yaml_files = sorted(
                [*directory.glob("*.yaml"), *directory.glob("*.yml")]
            )

        for yaml_path in yaml_files:
            try:
                if only is not None:
                    spec = yaml.safe_load(yaml_path.read_text()) or {}
                    if spec.get("name") not in only:
                        continue
                self._load_yaml(yaml_path, settings)
            except Exception:
                logger.exception("Failed to load agent from %s", yaml_path)

        if not self._agents:
            logger.warning(
                "No agents loaded from %s — seeding built-in default agent.",
                directory,
            )
            self._seed_default(settings)

        logger.info(
            "Loaded %d agent(s): %s",
            len(self._agents),
            ", ".join(self._agents.keys()),
        )

    def _load_yaml(self, yaml_path: Path, settings: Settings) -> None:
        spec: dict[str, Any] = yaml.safe_load(yaml_path.read_text()) or {}
        self._load_spec(spec, settings, source=yaml_path.name)

    def _load_spec(
        self, spec: dict[str, Any], settings: Settings, *, source: str = "spec"
    ) -> None:
        """Build and cache an Agent from a ``kind: Prompt`` spec dict.

        Used by both the YAML loader and the Cosmos loader.
        """
        name = spec.get("name")
        if not name:
            raise ValueError(f"Agent {source} is missing 'name'.")

        model_block = spec.get("model") or {}
        framework_provider = model_block.get("provider")
        model_id = model_block.get("id")

        provider_key = _map_provider(framework_provider)
        client = create_chat_client(
            settings,
            provider=provider_key,
            model=model_id,
        )

        factory = AgentFactory(
            client=client,
            bindings=TOOL_REGISTRY,
            safe_mode=True,
        )
        agent = factory.create_agent_from_dict(spec)
        apply_reasoning_options(agent, settings, provider_key)

        self._agents[name] = agent
        self._summaries[name] = AgentSummary(
            name=name,
            displayName=spec.get("displayName") or spec.get("display_name"),
            description=spec.get("description"),
        )
        logger.info("Loaded agent '%s' from %s", name, source)

    def _seed_default(self, settings: Settings) -> None:
        """Build the fallback default agent in code (no YAML present)."""
        client = create_chat_client(settings)
        default_name = settings.default_agent or "default"
        agent = Agent(
            client=client,
            name=default_name,
            instructions=settings.agent_system_prompt,
            tools=list(TOOL_REGISTRY.values()),
            default_options=reasoning_options(settings),
        )
        self._agents[default_name] = agent
        self._summaries[default_name] = AgentSummary(
            name=default_name,
            displayName="Default Assistant",
            description="Built-in fallback agent (no YAML files found).",
        )

    def load_from_cosmos(self, settings: Settings) -> None:
        """Load every persisted agent document into the registry.

        The built-in ``default`` agent is never sourced from Cosmos; any doc
        named after ``settings.default_agent`` is skipped. Existing in-memory
        agents (e.g. ``default`` loaded from YAML) are preserved.
        """
        from . import agent_repository

        default_name = settings.default_agent or "default"
        try:
            docs = agent_repository.list_agent_docs()
        except Exception:
            logger.exception("Failed to load agents from Cosmos.")
            return

        loaded = 0
        for doc in docs:
            name = doc.get("name")
            if not name or name == default_name:
                continue
            try:
                self._load_spec(spec_from_doc(doc), settings, source=f"cosmos:{name}")
                loaded += 1
            except Exception:
                logger.exception("Failed to load agent '%s' from Cosmos", name)

        logger.info("Loaded %d agent(s) from Cosmos.", loaded)

    def reload_from_cosmos(self, settings: Settings) -> None:
        """Drop all non-default agents and reload them from Cosmos.

        Cross-instance invalidation hook. This registry is per-process, so an
        admin mutation on one instance is invisible to others until they reload.
        A multi-instance deployment should call this on a schedule or via a
        pub/sub signal so instances converge; in-process mutations use
        ``upsert_agent`` / ``remove_agent`` directly. (Single-instance
        deployments — the default here — need neither.)
        """
        default_name = settings.default_agent or "default"
        for name in [n for n in self._agents if n != default_name]:
            self._agents.pop(name, None)
            self._summaries.pop(name, None)
        self.load_from_cosmos(settings)

    def upsert_agent(self, doc: dict[str, Any], settings: Settings) -> None:
        """Rebuild a single agent in-memory from its document (live update).

        Refuses to overwrite the built-in default agent.
        """
        name = doc.get("name")
        default_name = settings.default_agent or "default"
        if name == default_name:
            raise ValueError("The built-in default agent cannot be modified.")
        self._load_spec(spec_from_doc(doc), settings, source=f"cosmos:{name}")

    def remove_agent(self, name: str, settings: Settings) -> None:
        """Drop a single agent from memory. Refuses to remove the default."""
        default_name = settings.default_agent or "default"
        if name == default_name:
            raise ValueError("The built-in default agent cannot be removed.")
        self._agents.pop(name, None)
        self._summaries.pop(name, None)

    def get(self, name: str) -> Agent:
        if name not in self._agents:
            raise KeyError(name)
        return self._agents[name]

    def has(self, name: str) -> bool:
        return name in self._agents

    def list(self) -> list[AgentSummary]:
        return list(self._summaries.values())

    def names(self) -> list[str]:
        return list(self._agents.keys())
