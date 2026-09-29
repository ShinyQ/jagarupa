"""AI-ME Template — FastAPI entry (baseline §7)."""

import logging
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.v1.router import router as v1_router
from app.domains.chat.agent_registry import AgentRegistry
from app.core.config import get_settings
from app.db.cosmos import cosmos_configured, get_cosmos_gateway, reset_cosmos_gateway
from scripts.sync_cosmos import sync_cosmos_startup_bootstrap

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logger.info("FastAPI starting (env=%s)", settings.app_env)

    # Best-effort Cosmos bootstrap (database + required containers/indexes).
    # Safe to run repeatedly; startup continues even if bootstrap cannot run.
    try:
        sync_cosmos_startup_bootstrap()
    except Exception:
        logger.exception("Cosmos startup bootstrap failed")

    # Warm the single shared Cosmos client so every data-access site reuses it.
    if cosmos_configured(settings):
        try:
            app.state.cosmos = get_cosmos_gateway(settings)
        except Exception:
            logger.exception("Failed to initialise the shared Cosmos client")

    registry = AgentRegistry()
    db_enabled = cosmos_configured(settings)
    try:
        if db_enabled:
            # Built-in default stays file/code-based; everything else lives in
            # Cosmos. Seed the container from YAML on first run, then load.
            from app.domains.chat import agent_repository

            registry.load_from_dir(
                Path(settings.agents_dir),
                settings,
                only={settings.default_agent or "default"},
            )
            try:
                agent_repository.seed_from_yaml(settings)
            except Exception:
                logger.exception("Agent seeding from YAML failed")
            registry.load_from_cosmos(settings)
        else:
            # Local-only mode: load the full agent set from YAML files.
            registry.load_from_dir(Path(settings.agents_dir), settings)
    except Exception:
        logger.exception(
            "Failed to initialize AgentRegistry from %s", settings.agents_dir
        )
    app.state.agent_registry = registry

    yield

    # Close the shared Cosmos client on shutdown.
    reset_cosmos_gateway()


settings = get_settings()
app = FastAPI(
    title="AI-ME Template API",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if not settings.is_production else None,
    redoc_url="/redoc" if not settings.is_production else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = request.headers.get("x-request-id", str(uuid.uuid4()))
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["x-request-id"] = request_id
    return response


app.include_router(health_router, tags=["health"])
app.include_router(v1_router, prefix="/api/v1")
