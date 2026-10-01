"""016 T021, T038 (SC-009): eval data lives only in `_platform` and the eval tenant. The eval
repository refuses any other partition, the runner touches no seller partition, seller contexts
cannot read eval runs or results, operator routes take no tenant id, and summaries carry no tenant
ids, run ids or asset references."""

from __future__ import annotations

import asyncio

import pytest

from app.eval.models import EvalResult
from app.eval.repository import EvalRepository
from main import create_app
from tests.conftest import TENANT_A, USER_A, USER_B, make_settings
from tests.eval.doubles import MemDocStore, eval_stores
from tests.eval.test_runner import EVAL, eval_env

OPS = {"X-JR-Platform-Ops": "1"}


async def test_repository_refuses_seller_partitions():
    platform, results, log = eval_stores(EVAL)
    repo = EvalRepository(platform, results)
    with pytest.raises(ValueError):
        EvalRepository(MemDocStore(TENANT_A), results)
    with pytest.raises(ValueError):
        await repo.create_platform_doc(
            {"id": "x", "type": "preference_study", "tenantId": TENANT_A}
        )
    seller = EvalResult(
        id="eres-20261005-0200-full-abc123-GB-01-gpt-image-2",
        tenantId=TENANT_A,
        evalRunId="20261005-0200-full-abc123",
        briefId="GB-01",
        briefKind="generative",
        engineRequested="gpt-image-2",
        createdAt="2026-10-05T02:00:00Z",
    )
    with pytest.raises(ValueError):
        await repo.put_result(seller)
    assert log.partitions() <= {"_platform", EVAL}


async def test_seller_contexts_cannot_reach_eval_data_and_ops_take_no_tenant_id():
    cenv, log, _ = await eval_env(
        image_models_enabled="gpt-image-2", eval_max_image_calls=15, platform_ops_allowlist=USER_B
    )
    services = cenv.env.services
    try:
        run, _ = await services.eval.start("full", "v1", "manual", "u-ops")
        await asyncio.wait_for(services.eval._task, timeout=60)
        results = await services.eval.repo.list_results(run.evalRunId)
        campaign_run = next(r.runId for r in results if r.runId)
        assert all(r.tenantId == EVAL for r in results)
        assert all(o.assetRef.startswith(f"assets/{EVAL}/") for r in results for o in r.outputs)
        async with cenv.env.client_for(TENANT_A, USER_A) as seller:
            assert (await seller.get(f"/api/v1/runs/{campaign_run}")).status_code == 404
            listed = (await seller.get("/api/v1/runs")).json()["items"]
            assert campaign_run not in {r["runId"] for r in listed}
            refused = await seller.get(f"/api/v1/ops/eval/runs/{run.evalRunId}/results")
            assert refused.json()["error"]["code"] == "EVAL_FORBIDDEN"
        async with cenv.env.client_for(TENANT_A, USER_B, extra=OPS) as ops:
            # A tenant header on an operator call changes nothing: results stay eval tenant.
            items = (await ops.get(f"/api/v1/ops/eval/runs/{run.evalRunId}/results")).json()
        assert {i["result"]["tenantId"] for i in items["items"]} == {EVAL}
        summary = await services.eval.repo.get_summary(run.evalRunId)
        text = repr(summary)
        assert EVAL not in text and TENANT_A not in text and campaign_run not in text
        assert "assets/" not in text
        seller_audit = [e for e in cenv.env.audit.entries if e["tenantId"] == TENANT_A]
        assert not [e for e in seller_audit if e["action"].startswith("eval.")]
        assert log.partitions() <= {"_platform", EVAL}
    finally:
        await services.runs.shutdown()


def test_operator_routes_accept_no_tenant_id():
    app = create_app(settings=make_settings())
    spec = app.openapi()
    for path, item in spec["paths"].items():
        # 016 operator routes; 010 `ops/audit/{tenantId}` is its documented operator exception.
        if not path.startswith(
            (
                "/api/v1/ops/eval",
                "/api/v1/ops/studies",
                "/api/v1/ops/calibration",
                "/api/v1/ops/traces",
            )
        ):
            continue
        assert "tenant" not in path.lower()
        for op in item.values():
            names = [p["name"].lower() for p in op.get("parameters", [])]
            assert not [n for n in names if "tenant" in n and n != "x-jr-tenant-id"], path


# 016 T074: preference study tokens grant no tenant context; stimuli links stay in the study prefix.


async def test_study_token_grants_no_tenant_context():
    from app.core.errors import JrError
    from app.eval.studies import check_study_path
    from tests.eval.test_study_access import issue, open_study, rater_client, study_env, token_of

    env, blobs, log = await study_env()
    try:
        study_id = await open_study(env)
        token = token_of((await issue(env, study_id))[0])
        async with rater_client(env, token) as rater:
            assert (await rater.get("/api/v1/study/session")).status_code == 200
            for path in ("/api/v1/runs", "/api/v1/me", "/api/v1/ops/studies"):
                res = await rater.get(path)
                assert res.status_code in (401, 403), (path, res.status_code)
        async with env.client_for(TENANT_A, USER_A, extra={"X-JR-Study-Token": token}) as seller:
            # A seller session carrying a study token gains no operator or study scope.
            refused = await seller.get(f"/api/v1/ops/studies/{study_id}")
            assert refused.json()["error"]["code"] == "EVAL_FORBIDDEN"
        assert blobs.links and all(p.startswith("platform/eval/studies/") for p in blobs.links)
        for bad in ("platform/eval/golden/v1/photos/a.jpg", "platform/calibration/x/a.jpg"):
            with pytest.raises(JrError):
                check_study_path(bad)
        assert log.partitions() <= {"_platform", EVAL}
        assert not [e for e in env.audit.entries if e["tenantId"] == TENANT_A]
    finally:
        await env.services.runs.shutdown()


# 016 T049: the trace view is operator only, resolves the run server-side and returns only
# registry attributes with sensitivity id, enum or metric.


async def test_trace_view_is_operator_only_and_attribute_safe():
    import json

    from app.telemetry import attributes_gen as reg
    from tests.eval.test_traces import RUN_ID, TRACE, row, trace_env

    leaky = row(
        1,
        **{
            "jagarupa.step": "brief",
            "jagarupa.tenant": TENANT_A,
            "gen_ai.prompt": "rahasia",
            "jagarupa.brief_text": "Promo sambal",
            "url.full": "https://acct.blob.core.windows.net/x?sig=abc",
        },
    )
    env, locator, _ = await trace_env([row(0), leaky])
    try:
        for client in (
            env.client_for(TENANT_A, USER_A),
            env.client_for(TENANT_A, USER_A, extra=OPS),
        ):
            async with client:
                res = await client.get(f"/api/v1/ops/traces/{RUN_ID}")
            assert res.json()["error"]["code"] == "EVAL_FORBIDDEN"
        assert locator.calls == []
        async with env.client_for("t-umkm-bravo", USER_B, extra=OPS) as ops:
            body = (await ops.get(f"/api/v1/ops/traces/{RUN_ID}")).json()
        # Resolved by run id only; the caller's tenant header plays no part.
        assert locator.calls == [RUN_ID] and body["traceId"] == TRACE
        for span in body["spans"]:
            for name in span["attributes"]:
                assert reg.ATTRIBUTES[name][1] in {"id", "enum", "metric"}
        text = json.dumps(body)
        assert "rahasia" not in text and "sig=" not in text and "Promo sambal" not in text
    finally:
        await env.services.runs.shutdown()
