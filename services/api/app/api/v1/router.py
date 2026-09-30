from fastapi import APIRouter

from . import (
    audit,
    brand,
    campaign_library,
    campaigns,
    credits,
    engines,
    generations,
    identity,
    library,
    me,
    runs,
    tenant,
)

router = APIRouter()
for module in (
    identity,
    me,
    audit,
    tenant,
    engines,
    generations,
    credits,
    runs,
    library,
    brand,
    campaigns,
    campaign_library,
):
    router.include_router(module.router)
