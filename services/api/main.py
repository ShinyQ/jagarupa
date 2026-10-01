"""JagaRupa api entry point (FastAPI, internal ingress behind the Next.js BFF)."""

from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from app.api.health import router as health_router
from app.api.internal.tools import router as internal_tools_router
from app.api.v1.router import router as v1_router
from app.core.config import Settings, get_settings
from app.core.errors import install_error_handlers
from app.core.telemetry import configure_telemetry
from app.runs.recovery import recover_interrupted_runs
from app.services import Services

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def create_app(services: Services | None = None, settings: Settings | None = None) -> FastAPI:
    settings = settings or (services.settings if services else get_settings())

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_telemetry(settings)
        owned = app.state.services is None
        if owned:
            app.state.services = Services.from_cosmos(settings)
        current: Services = app.state.services
        app.state.caller_verifier = current.caller_verifier
        await recover_interrupted_runs(current.runs, current.tenants)
        if current.rules_store is not None and not await current.rules_store.start():
            # Fail closed (008): pre-check and admissions refuse with RULES_UNAVAILABLE.
            logger.error("rules packs unavailable at startup; campaign admissions are refused")
        if owned and settings.library_reconciler_enabled and current.library_reconciler:
            current.library_reconciler.start()
        if owned and settings.brand_reconciler_enabled and current.brand_reconciler:
            current.brand_reconciler.start()
        if owned and settings.planner_dispatcher_enabled and current.planner is not None:
            current.planner.start()
        # 016: weekly and post-deploy eval runs, restart recovery and the monthly purge.
        if owned and settings.eval_scheduler_enabled and current.eval_scheduler is not None:
            current.eval_scheduler.start()
        logger.info("JagaRupa api started (env=%s)", settings.app_env)
        try:
            yield
        finally:
            if owned:
                await current.close()
            else:
                if current.planner is not None:
                    await current.planner.stop()
                if current.eval is not None:
                    await current.eval.shutdown()
                await current.runs.shutdown()

    app = FastAPI(
        title="JagaRupa api",
        version=settings.app_version,
        description="Internal api behind the Next.js BFF. Tenant comes only from the verified "
        "caller headers built by the web tier from the signed session.",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
    )
    app.state.services = services
    app.state.caller_verifier = services.caller_verifier if services else None
    install_error_handlers(app)

    @app.middleware("http")
    async def request_id(request: Request, call_next):
        rid = request.headers.get("x-request-id", "")[:64] or str(uuid.uuid4())
        request.state.request_id = rid
        response = await call_next(request)
        response.headers["x-request-id"] = rid
        return response

    app.include_router(health_router, tags=["health"])
    app.include_router(v1_router, prefix="/api/v1")
    app.include_router(internal_tools_router)
    return app


app = create_app()
