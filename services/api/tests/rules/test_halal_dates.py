"""T052 (SC-008, FR-059 to FR-061): halal status by Asia/Jakarta check date. HAL-05 is inactive
before its 60-day notice window, INFO inside it and MAJOR from 18 Oct 2026; `tidak_perlu` exempts;
a certificate expiring between pre-check and the final gate is caught at the final gate; the
`halal_mark` directive exists only with a valid certificate on the check date."""

from __future__ import annotations

from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from app.campaign.hooks.base import BrandContext
from app.campaign.models import CampaignBrief
from app.rules.hook_impl import RulesHookImpl
from tests.rules.doubles import store_for

CTX = SimpleNamespace(tenant_id="t-umkm-busari")
DATES = [date(2026, 8, 18), date(2026, 8, 19), date(2026, 10, 17), date(2026, 10, 18)]
OFFSETS = {"valid": 365, "expiring": 10, "expired": -10, "none": None}


def brand(
    status: str, at: date, answer: str = "belum", expires: date | None = None
) -> BrandContext:
    halal: dict = {"status": "none" if status == "none" else "valid"}
    if status != "none":
        halal["expiresAt"] = (expires or at + timedelta(days=OFFSETS[status])).isoformat()
    return BrandContext(
        brand_id="b-01JAGARUPABRAND0001",
        kit_version=1,
        source="auto_brand_kit",
        register="santai_umkm",
        presets=[],
        category="makanan_olahan",
        product={"skuClusterId": "sku-busarikeripik01", "halal": halal, "registrations": []},
        profile={"halalAnswer": answer},
    )


def brief(**extra) -> CampaignBrief:
    body = {
        "schemaVersion": 1,
        "productSkuClusterId": "sku-busarikeripik01",
        "goal": "new_product",
        "channels": ["ig_feed_4x5"],
        "languages": ["id"],
    }
    body.update(extra)
    return CampaignBrief.model_validate(body)


@pytest.fixture(scope="module")
def hook() -> RulesHookImpl:
    return RulesHookImpl(store_for())


async def precheck(hook: RulesHookImpl, at: date, b: BrandContext, **extra):
    hook.today = lambda: at
    return await hook.precheck(CTX, brief(**extra), b)


@pytest.mark.parametrize("at", DATES, ids=str)
@pytest.mark.parametrize("status", sorted(OFFSETS))
async def test_hal05_matrix(hook, at, status):
    findings = [f for f in await precheck(hook, at, brand(status, at)) if f.ruleId == "HAL-05"]
    certified = status in ("valid", "expiring")
    if at < date(2026, 8, 19) or certified:
        assert findings == []
    elif at < date(2026, 10, 18):
        assert [(f.severity, f.detector, f.ruleSeverity) for f in findings] == [
            ("INFO", "notice", "MAJOR")
        ]
    else:
        assert [f.severity for f in findings] == ["MAJOR"]
        assert findings[0].confirmable is True
        assert "certification_in_progress" in findings[0].confirmReasonIds


async def test_tidak_perlu_is_exempt(hook):
    at = date(2026, 10, 18)
    findings = await precheck(hook, at, brand("none", at, answer="tidak_perlu"))
    assert not [f for f in findings if f.ruleId == "HAL-05"]


# HAL-01 and HAL-04 are effective from 2026-09-30 (pack dates); before that they are inactive.
@pytest.mark.parametrize("at", [d for d in DATES if d >= date(2026, 9, 30)], ids=str)
@pytest.mark.parametrize("status", sorted(OFFSETS))
async def test_halal_directive_only_with_valid_certificate(hook, at, status):
    hook.today = lambda: at
    b = brand(status, at)
    rules = await hook.copy_checks(CTX, None, brief(showHalalMark=True), b)
    directives = [d for d in rules.directives if d["type"] == "halal_mark"]
    if status in ("valid", "expiring"):
        assert len(directives) == 1 and directives[0]["assetRef"] == "halal_mark_official"
        assert directives[0]["validUntil"] == b.product["halal"]["expiresAt"]
    else:
        assert directives == []
    pre = await precheck(hook, at, b, showHalalMark=True)
    blocked = [f for f in pre if f.ruleId == "HAL-01" and f.severity == "BLOCKER"]
    assert bool(blocked) == (status not in ("valid", "expiring"))


async def test_expiry_between_precheck_and_final_gate(hook):
    expires = date(2026, 10, 10)
    b = brand("valid", date(2026, 10, 1), answer="sudah_halal", expires=expires)
    pre = await precheck(hook, date(2026, 10, 1), b, showHalalMark=True)
    assert not [f for f in pre if f.ruleId in ("HAL-01", "HAL-04")]
    hook.today = lambda: date(2026, 10, 11)
    final = await hook.text_checks(
        CTX, {"ocr": "Keripik halal Bu Sari"}, brief(showHalalMark=True), b, "final"
    )
    ids = {(f["ruleId"], f["severity"]) for f in final.rule_findings}
    assert ("HAL-01", "BLOCKER") in ids and ("HAL-04", "BLOCKER") in ids
    assert not [d for d in final.directives if d["type"] == "halal_mark"]
