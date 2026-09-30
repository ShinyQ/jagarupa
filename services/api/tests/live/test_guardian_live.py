"""T037, T045 (FR-020, FR-021 to FR-031, SC-002): Guardian against `dev` on stored images only.
Manual dispatch: needs `az login`, services/api/.env from azd and JR_LIVE_TESTS=1 (skipped
otherwise). Quota-safe: 3 fixed images, at most 2 first-pass calls and 1 final judge, no image
generation. Fixture images live under `platform/calibration/guardian-live/` of the `assets`
container and are downloaded to `GUARDIAN_LIVE_DIR` before the run:
`signboard.png` (visible shop text), `recolored.png` + `cutout.png` (product recolored after
composite-back) and `clean.png` (clean composite), plus `borderline.png` for the escalation case.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from app.campaign.hooks.base import BrandContext
from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID, get_settings
from app.guardian.engine import Subject
from app.services import Services
from app.tenancy.context import TenantContext

pytestmark = pytest.mark.live

LIVE_DIR = Path(os.environ.get("GUARDIAN_LIVE_DIR", "guardian-live"))
RUN = "r-01JAGARUPALIVE0007AA"


def brand() -> BrandContext:
    return BrandContext(
        brand_id="b-live",
        kit_version=1,
        source="auto_brand_kit",
        register="santai_umkm",
        presets=[],
        rubric={
            "scoring": {"pass_threshold": 75, "min_criterion_ratio": 0.6},
            "hard_gates": [{"id": "PROD-01", "method": "code+vision"}],
            "criteria": [{"id": "imagery_style", "weight": 20, "method": ["vision"]}],
        },
    )


@pytest.fixture(scope="module")
async def live():
    services = Services.from_cosmos(get_settings())
    tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
    ctx = TenantContext.for_member(tenant, DEMO_USER_ID, ["owner"], False, "live-guardian")
    yield services, ctx
    if services.closer is not None:
        await services.closer.close()


def subject(name: str, cand: str, **kw) -> Subject:
    return Subject(
        stage="in_loop",
        run_id=RUN,
        subject_id=cand,
        candidate_id=cand,
        loop=0,
        attempt=1,
        image=(LIVE_DIR / name).read_bytes(),
        brand=brand(),
        **kw,
    )


async def test_signboard_short_circuits(live):
    services, ctx = live
    result = await services.guardian.evaluate(
        ctx, subject("signboard.png", "cand-01JAGARUPALIVESIGN1")
    )
    gates = {g.gateId: g.result for g in result.verdict.hardGates or []}
    assert gates["SLP-G01"] == "fail" and result.verdict.judge == "code_only"


async def test_recolored_product_is_post(live):
    services, ctx = live
    result = await services.guardian.evaluate(
        ctx,
        subject(
            "recolored.png",
            "cand-01JAGARUPALIVERECO1",
            product_box=(0.3, 0.35, 0.4, 0.4),
            cutout=(LIVE_DIR / "cutout.png").read_bytes(),
        ),
    )
    c09 = [f for f in result.verdict.findings if f.ruleId == "SLP-C09"]
    assert c09 and c09[0].fix == "post"


async def test_clean_composite_first_pass_and_usage(live):
    services, ctx = live
    started = time.monotonic()
    result = await services.guardian.evaluate(
        ctx, subject("clean.png", "cand-01JAGARUPALIVECLN01")
    )
    assert result.verdict.judge in ("first_pass", "final")
    code = next(p for p in result.verdict.phases or [] if p.phase == "code")
    assert (code.durationMs or 0) < 3000  # FR-020 code phase budget (single sample)
    assert result.doc["usage"], "usage entries recorded"
    assert time.monotonic() - started < 90


async def test_borderline_escalates(live):
    services, ctx = live
    result = await services.guardian.evaluate(
        ctx, subject("borderline.png", "cand-01JAGARUPALIVEBRD01")
    )
    if result.verdict.borderline:
        roles = [j.role for j in result.verdict.judges or [] if j.status != "skipped"]
        assert "final" in roles
