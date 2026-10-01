"""T023: a BLOCKER pre-check refusal writes `rules.precheck_refused` with rule ids, severities and
pack versions only (never text); MAJOR-only refusals and passes write nothing."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.campaign import admission
from app.campaign.models import PrecheckFinding
from app.core.errors import JrError
from app.health.precheck_audit import PrecheckRefusalAudit, refusal_after
from app.tenancy.audit import AuditWriter
from tests.doubles import MemAuditRepository


def finding(rule: str, severity: str, **extra):
    return PrecheckFinding(
        ruleId=rule, severity=severity, field="claims.0", messageKey="rules.x", **extra
    )


def test_after_shape_has_ids_only():
    after = refusal_after(
        [
            finding("HAL-01", "BLOCKER", packId="Umkm-Food", packVersion=3),
            finding("HAL-01", "BLOCKER"),
            finding("CLM-02", "BLOCKER"),
            finding("MKT-ALL-04", "MAJOR"),
        ]
    )
    assert after == {
        "ruleIds": ["HAL-01", "CLM-02"],
        "severities": ["BLOCKER", "BLOCKER"],
        "packVersions": ["umkm-food@3"],
        "stage": "precheck",
    }
    assert refusal_after([finding("MKT-ALL-04", "MAJOR")]) is None


async def test_admission_refusal_is_audited(env, monkeypatch):
    repo = MemAuditRepository()
    deps = SimpleNamespace(audit=AuditWriter(repo))
    ctx = env.ctx("t-umkm-alpha")
    brief = SimpleNamespace(
        productSkuClusterId=None,
        channels=["ig_feed_4x5"],
        confirmedMajorRuleIds=[],
        majorConfirmations=[],
    )

    async def fake_resolve(*_):
        return SimpleNamespace(rubric=None)

    async def refuse(*_):
        return [finding("HAL-01", "BLOCKER")]

    async def none(*_, **__):
        return None

    monkeypatch.setattr(admission, "validate_brief", lambda b: None)
    monkeypatch.setattr(admission, "check_product_count", lambda b, p: None)
    monkeypatch.setattr(admission.plan, "skips_generation", lambda c: True)
    monkeypatch.setattr(admission.hooks, "get", lambda name: SimpleNamespace(resolve=fake_resolve))
    monkeypatch.setattr(admission, "profile_for", lambda p, b: p)
    monkeypatch.setattr(admission, "product_readiness", none)
    monkeypatch.setattr(admission, "check_regulated_display", lambda b, br: None)
    monkeypatch.setattr(admission, "validate_style_pins", none)
    monkeypatch.setattr(admission, "run_precheck", refuse)
    with pytest.raises(JrError) as exc:
        await admission.check(deps, ctx, brief, profile=SimpleNamespace())
    assert exc.value.code == "CLAIM_BLOCKED"
    # The 010 chain may add its genesis entry first; exactly one refusal entry is written.
    refused = [e for e in repo.entries if e["action"] == "rules.precheck_refused"]
    assert len(refused) == 1
    entry = refused[0]
    assert entry["action"] == "rules.precheck_refused" and entry["target"] == "campaign"
    assert entry["after"]["ruleIds"] == ["HAL-01"] and entry["tenantId"] == "t-umkm-alpha"
    assert "claims" not in str(entry) and "messageKey" not in str(entry)


async def test_audit_failure_never_hides_refusal():
    class Broken:
        async def record(self, *args, **kwargs):
            raise RuntimeError("down")

    await PrecheckRefusalAudit(Broken()).record(
        SimpleNamespace(tenant_id="t"), [finding("HAL-01", "BLOCKER")]
    )
