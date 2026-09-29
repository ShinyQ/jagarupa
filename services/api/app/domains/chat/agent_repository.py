"""Cosmos-backed persistence for user-managed agent definitions.

The built-in ``default`` agent ("AI-ME Assistant") is intentionally NOT stored
here — it remains file/code based. Every other agent lives as one document in
the ``cosmos_agents_container`` container, partitioned by ``/name`` (``id`` is
also the agent name, so each agent is a single point-read).

Document shape::

    {
        "id": "code-assistant",
        "name": "code-assistant",
        "displayName": "Code Assistant",
        "description": "...",
        "instructions": "...",
        "tools": ["calculator", "get_datetime"],
        "provider": null,
        "model": null,
        "createdAt": "2026-...",
        "updatedAt": "2026-..."
    }
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from app.core.config import get_settings

if TYPE_CHECKING:
    from app.core.config import Settings

logger = logging.getLogger(__name__)

# Fields persisted on an agent document (besides the system fields id/timestamps).
AGENT_FIELDS = (
    "name",
    "displayName",
    "description",
    "instructions",
    "tools",
    "provider",
    "model",
)


def _get_agents_container():
    from app.db.cosmos import get_cosmos_gateway

    settings = get_settings()
    return get_cosmos_gateway(settings).container(settings.cosmos_agents_container)


def _public_doc(item: dict[str, Any]) -> dict[str, Any]:
    """Strip Cosmos system fields (``_rid``/``_etag``/...) for API responses."""
    doc = {key: item.get(key) for key in AGENT_FIELDS}
    doc["id"] = item.get("id") or item.get("name")
    doc["createdAt"] = item.get("createdAt")
    doc["updatedAt"] = item.get("updatedAt")
    return doc


def list_agent_docs() -> list[dict[str, Any]]:
    container = _get_agents_container()
    items = list(
        container.query_items(
            query="SELECT * FROM c ORDER BY c.displayName ASC",
            enable_cross_partition_query=True,
        )
    )
    return [_public_doc(item) for item in items]


def get_agent_doc(name: str) -> dict[str, Any] | None:
    container = _get_agents_container()
    try:
        item = container.read_item(item=name, partition_key=name)
    except Exception:  # CosmosResourceNotFoundError and friends
        return None
    return _public_doc(item)


def upsert_agent_doc(doc: dict[str, Any]) -> dict[str, Any]:
    """Create or replace an agent document. ``doc`` must contain ``name``."""
    container = _get_agents_container()
    name = doc["name"]
    now = datetime.now(UTC).isoformat()

    existing = None
    try:
        existing = container.read_item(item=name, partition_key=name)
    except Exception:
        existing = None

    record: dict[str, Any] = {key: doc.get(key) for key in AGENT_FIELDS}
    record["id"] = name
    record["name"] = name
    record["tools"] = list(doc.get("tools") or [])
    record["createdAt"] = (existing or {}).get("createdAt") or now
    record["updatedAt"] = now

    container.upsert_item(record)
    return _public_doc(record)


def delete_agent_doc(name: str) -> None:
    container = _get_agents_container()
    try:
        container.delete_item(item=name, partition_key=name)
    except Exception:
        # Already gone — treat as success (idempotent delete).
        logger.info("Agent doc '%s' not found on delete; ignoring.", name)


def _doc_from_yaml(spec: dict[str, Any]) -> dict[str, Any]:
    """Convert a ``kind: Prompt`` YAML spec into our flat Cosmos doc shape."""
    tools: list[str] = []
    for tool in spec.get("tools") or []:
        bindings = tool.get("bindings") or []
        if bindings:
            for binding in bindings:
                if binding.get("name"):
                    tools.append(binding["name"])
        elif tool.get("name"):
            tools.append(tool["name"])

    model_block = spec.get("model") or {}
    return {
        "name": spec.get("name"),
        "displayName": spec.get("displayName") or spec.get("display_name"),
        "description": spec.get("description"),
        "instructions": spec.get("instructions"),
        "tools": tools,
        "provider": model_block.get("provider"),
        "model": model_block.get("id"),
    }


def seed_from_yaml(settings: Settings) -> int:
    """Seed Cosmos from non-default YAML files when the container is empty.

    Returns the number of agents seeded (0 if the container already had docs or
    no YAML files were found).
    """
    try:
        existing = list_agent_docs()
    except Exception:
        logger.exception("Could not read agents container for seeding.")
        return 0

    if existing:
        return 0

    directory = Path(settings.agents_dir)
    if not directory.exists() or not directory.is_dir():
        return 0

    default_name = settings.default_agent or "default"
    seeded = 0
    for yaml_path in sorted([*directory.glob("*.yaml"), *directory.glob("*.yml")]):
        try:
            spec = yaml.safe_load(yaml_path.read_text()) or {}
        except Exception:
            logger.exception("Failed to parse %s during seeding", yaml_path)
            continue

        name = spec.get("name")
        if not name or name == default_name:
            continue

        try:
            upsert_agent_doc(_doc_from_yaml(spec))
            seeded += 1
        except Exception:
            logger.exception("Failed to seed agent '%s' into Cosmos", name)

    if seeded:
        logger.info("Seeded %d agent(s) into Cosmos from YAML.", seeded)
    return seeded
