"""T060 (constitution II): tenant B cannot read tenant A's Guardian report, evidence links (also
not with a valid ref of A under B's own run id) or fingerprints; fingerprint history never
crosses brands or tenants; tenant ids never appear in the report."""

from __future__ import annotations

import pytest

from app.campaign import hooks
from app.guardian.repository import append_fingerprint
from tests.campaign.conftest import TENANT_A, TENANT_B
from tests.campaign.test_campaign_api import seed_campaign_run
from tests.guardian.test_engine_flow import guardian_env, run_to_end


@pytest.fixture
async def genv():
    built = await guardian_env()
    yield built
    await built[0].env.services.runs.shutdown()
    hooks.reset()


async def test_report_and_evidence_isolated(genv):
    cenv, repo, _ = genv
    run_id, run = await run_to_end(cenv)
    assert run["state"] == "succeeded"
    docs = await repo.list_run_verdicts(cenv.ctx(TENANT_A), run_id)
    doc = docs[0]
    ref = (doc.get("fidelity") or {}).get("candRef") or doc.get("overviewRef")
    assert ref

    async with cenv.client(TENANT_A) as client:
        own = await client.get(f"/api/v1/runs/{run_id}/guardian")
        assert own.status_code == 200
        assert TENANT_A not in own.text and "tenantId" not in own.text

    b_run = (await seed_campaign_run(cenv, TENANT_B, with_events=False))["runId"]
    async with cenv.client(TENANT_B) as client:
        res = await client.get(f"/api/v1/runs/{run_id}/guardian")
        assert res.status_code == 404
        res = await client.get(
            f"/api/v1/runs/{run_id}/guardian/evidence-link",
            params={"verdictId": doc["id"], "ref": ref},
        )
        assert res.status_code == 404
        res = await client.get(
            f"/api/v1/runs/{b_run}/guardian/evidence-link",
            params={"verdictId": doc["id"], "ref": ref},
        )
        assert res.status_code == 404
        assert res.json()["error"]["code"] == "GUARDIAN_EVIDENCE_NOT_FOUND"
    assert await repo.list_run_verdicts(cenv.ctx(TENANT_B), run_id) == []
    assert await repo.get_verdict(cenv.ctx(TENANT_B), doc["id"]) is None


async def test_fingerprints_never_cross_tenants_or_brands(genv):
    cenv, repo, _ = genv
    a, b = cenv.ctx(TENANT_A), cenv.ctx(TENANT_B)
    entry = {"runId": "r-01JAGARUPARUN0000AA", "phash": "ff00ff00ff00ff00", "centroid": [0.5, 0.5]}
    await append_fingerprint(repo, a, "b-shared", entry)
    assert (await repo.get_fingerprints(b, "b-shared"))[0] is None
    assert (await repo.get_fingerprints(a, "b-other"))[0] is None
    doc, _ = await repo.get_fingerprints(a, "b-shared")
    assert doc is not None and doc["tenantId"] == TENANT_A and len(doc["entries"]) == 1
    await append_fingerprint(repo, a, "b-shared", entry)
    doc, _ = await repo.get_fingerprints(a, "b-shared")
    assert len(doc["entries"]) == 1  # one entry per run
