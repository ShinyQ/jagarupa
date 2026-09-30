from fastapi import APIRouter

from . import (
    audit,
    brand,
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
):
    router.include_router(module.router)
