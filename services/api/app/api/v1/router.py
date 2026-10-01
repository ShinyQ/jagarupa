from fastapi import APIRouter, Depends

from app.eval.ops_guard import require_platform_ops

from . import (
    approvals,
    audit,
    auth_password,
    brand,
    brand_health,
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
    notifications,
    ops_audit,
    ops_brand_health,
    ops_calibration,
    ops_eval,
    ops_studies,
    ops_traces,
    planner,
    playbook,
    rules,
    runs,
    study,
    tenant,
)

router = APIRouter()
for module in (
    identity,
    auth_password,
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
    playbook,
    rules,
    planner,
    approvals,
    notifications,
    ops_audit,
    brand_health,
    ops_brand_health,
):
    router.include_router(module.router)

# 016: platform operator routes (no tenant id accepted) and the token-only study routes.
for module in (ops_eval, ops_studies, ops_calibration, ops_traces):
    router.include_router(module.router, dependencies=[Depends(require_platform_ops)])
router.include_router(study.router)
