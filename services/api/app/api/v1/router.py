from fastapi import APIRouter

from . import (
    audit,
    brand,
    campaign_library,
    campaigns,
    channel_packs,
    credits,
    engines,
    generations,
    guardian,
    identity,
    library,
    listing_pack,
    me,
    planner,
    playbook,
    rules,
    runs,
    tenant,
    voice,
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
    listing_pack,
    channel_packs,
    guardian,
    voice,
    playbook,
    rules,
    planner,
):
    router.include_router(module.router)
