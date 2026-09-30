from fastapi import APIRouter

from . import (
    audit,
    brand,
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
):
    router.include_router(module.router)
