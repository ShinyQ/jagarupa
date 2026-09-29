"""Agent management API — CRUD over Cosmos-backed agent definitions.

Mounted under ``/api/v1/admin/agents``. Distinct from the read-only picker
endpoint ``GET /api/v1/agents`` (in ``app/domains/chat/router.py``), which returns
lightweight summaries from the in-memory registry.

The built-in ``default`` agent ("AI-ME Assistant") is file/code based and cannot
be created, edited, or deleted through these endpoints. Every write also updates
the live in-memory ``AgentRegistry`` so the chat picker and runtime reflect
changes without a restart.
"""

from __future__ import annotations

import logging
import re

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings
from app.domains.chat import agent_repository
from app.domains.chat.agent_registry import AgentRegistry
from app.domains.chat.tool_registry import TOOL_REGISTRY

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/agents", tags=["agents-admin"])

_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


# ── Models ────────────────────────────────────────────────────────────────────


class AgentWriteBase(BaseModel):
    displayName: str | None = None
    description: str | None = None
    instructions: str = ""
    tools: list[str] = Field(default_factory=list)
    provider: str | None = None
    model: str | None = None


class AgentCreateRequest(AgentWriteBase):
    name: str


class AgentUpdateRequest(AgentWriteBase):
    pass


class AvailableTool(BaseModel):
    name: str
    description: str


# ── Helpers ───────────────────────────────────────────────────────────────────


def _get_registry(request: Request) -> AgentRegistry | None:
    return getattr(request.app.state, "agent_registry", None)


def _require_db(settings: Settings) -> None:
    if settings.skip_database:
        raise HTTPException(status_code=503, detail="Database is disabled.")
    if not settings.cosmos_db_url or not settings.cosmos_db_key:
        raise HTTPException(status_code=503, detail="Cosmos DB is not configured.")


def _validate_tools(tools: list[str]) -> None:
    unknown = [name for name in tools if name not in TOOL_REGISTRY]
    if unknown:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown tool(s): {', '.join(unknown)}",
        )


def _reject_default(name: str, settings: Settings) -> None:
    if name == (settings.default_agent or "default"):
        raise HTTPException(
            status_code=400,
            detail="The built-in default agent cannot be managed here.",
        )


def _sync_registry(request: Request, doc: dict, settings: Settings) -> None:
    registry = _get_registry(request)
    if registry is None:
        return
    try:
        registry.upsert_agent(doc, settings)
    except Exception:
        logger.exception("Failed to sync agent '%s' into registry", doc.get("name"))


# ── Endpoints ─────────────────────────────────────────────────────────────────


@router.get("/available-tools", response_model=list[AvailableTool])
async def available_tools() -> list[AvailableTool]:
    """List tool keys exposed to agents, with a short description each."""
    result: list[AvailableTool] = []
    for name, func in sorted(TOOL_REGISTRY.items()):
        doc = (func.__doc__ or "").strip().splitlines()
        result.append(
            AvailableTool(name=name, description=doc[0].strip() if doc else "")
        )
    return result


@router.get("")
async def list_agents(settings: Settings = Depends(get_settings)) -> list[dict]:
    _require_db(settings)
    try:
        return agent_repository.list_agent_docs()
    except Exception as exc:
        logger.exception("Failed to list agents")
        raise HTTPException(status_code=502, detail="Failed to list agents.") from exc


@router.get("/{name}")
async def get_agent(
    name: str, settings: Settings = Depends(get_settings)
) -> dict:
    _require_db(settings)
    doc = agent_repository.get_agent_doc(name)
    if doc is None:
        raise HTTPException(status_code=404, detail=f"Agent {name!r} not found.")
    return doc


@router.post("", status_code=201)
async def create_agent(
    request: Request,
    payload: AgentCreateRequest,
    settings: Settings = Depends(get_settings),
) -> dict:
    _require_db(settings)
    name = payload.name.strip()
    if not _NAME_RE.match(name):
        raise HTTPException(
            status_code=400,
            detail="Name must be lowercase alphanumeric with hyphens.",
        )
    _reject_default(name, settings)
    _validate_tools(payload.tools)

    if agent_repository.get_agent_doc(name) is not None:
        raise HTTPException(status_code=409, detail=f"Agent {name!r} already exists.")

    doc = payload.model_dump()
    doc["name"] = name
    saved = agent_repository.upsert_agent_doc(doc)
    _sync_registry(request, saved, settings)
    return saved


@router.put("/{name}")
async def update_agent(
    name: str,
    request: Request,
    payload: AgentUpdateRequest,
    settings: Settings = Depends(get_settings),
) -> dict:
    _require_db(settings)
    _reject_default(name, settings)
    _validate_tools(payload.tools)

    if agent_repository.get_agent_doc(name) is None:
        raise HTTPException(status_code=404, detail=f"Agent {name!r} not found.")

    doc = payload.model_dump()
    doc["name"] = name
    saved = agent_repository.upsert_agent_doc(doc)
    _sync_registry(request, saved, settings)
    return saved


@router.delete("/{name}", status_code=204)
async def delete_agent(
    name: str,
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    _require_db(settings)
    _reject_default(name, settings)

    agent_repository.delete_agent_doc(name)
    registry = _get_registry(request)
    if registry is not None:
        try:
            registry.remove_agent(name, settings)
        except Exception:
            logger.exception("Failed to remove agent '%s' from registry", name)
