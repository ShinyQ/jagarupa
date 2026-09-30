from fastapi import APIRouter

from . import audit, credits, engines, identity, library, me, runs, tenant

router = APIRouter()
for module in (identity, me, audit, tenant, engines, credits, runs, library):
    router.include_router(module.router)
