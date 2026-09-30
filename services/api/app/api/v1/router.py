from fastapi import APIRouter

from . import audit, credits, engines, identity, me, runs, tenant

router = APIRouter()
for module in (identity, me, audit, tenant, engines, credits, runs):
    router.include_router(module.router)
