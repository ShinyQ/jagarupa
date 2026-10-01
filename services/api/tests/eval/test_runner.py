"""016 T027, T031, T043: the eval runner drives real admissions in the eval tenant (in-process
doubles only): the must-refuse suite refuses 5/5 before any model or image call and writes the
post-deploy gate; a budget-capped full run auto-picks, ends `partial` and publishes a valid,
tenant-free summary. One eval run at a time."""

from __future__ import annotations

import asyncio

import pytest

from app.core.errors import JrError
from app.eval.context import EvalContext
from app.eval.seed import EvalTenantSeeder
from app.eval.summary import validate
from tests.brand.conftest import _seed
from tests.campaign.conftest import build_campaign_env, seed_product
from tests.conftest import make_settings, wait_terminal
from tests.eval.doubles import MemEvalBlobs, eval_stores

EVAL = "t-jr-eval"
SHA = "4f2c9e1ab"


async def eval_env(rules_store=None, **settings):
    platform, results, log = eval_stores(EVAL)
    blobs = MemEvalBlobs()
    extra = {"rules_store": rules_store} if rules_store is not None else {}
    cenv = await build_campaign_env(
        settings=make_settings(code_version=SHA, **settings),
        eval_platform_store=platform,
        eval_results_store=results,
        eval_blobs=blobs,
        **extra,
    )
    services = cenv.env.services
    seeder = EvalTenantSeeder(services, services.eval.repo, blobs)
    ctx, created = await seeder.ensure_tenant()
    assert created
    lib = cenv.brand_env.lib
    seeded = await _seed(lib, EVAL)
    body = {
        "logoAssetId": seeded["logo"],
        "noLogo": False,
        "productAssetIds": seeded["products"],
        "businessName": "Sambal Rasa Nusa",
        "answers": {"category": "makanan_olahan", "channels": ["instagram"]},
    }
    accepted = await services.runs.start(ctx, "brand_kit", body, permission="brand.write")
    assert (await wait_terminal(cenv.env, EVAL, accepted.runId, timeout=30))["state"] == "succeeded"
    draft = await services.brand.get_draft(ctx)
    await services.brand.confirm_draft(ctx, draft.etag, origin_kind="seed")
    product = await seed_product(lib, EVAL)
    golden = services.eval.golden.load("v1")
    await services.eval.repo.put_seed(
        {
            "datasetVersion": "v1",
            "products": {
                ref: {
                    "runnable": True,
                    "skuClusterId": product["sku"],
                    "assetId": product["assetId"],
                }
                for ref in golden.products
            },
        }
    )
    return cenv, log, blobs


async def finish(service, eval_run_id: str):
    await asyncio.wait_for(service._task, timeout=60)
    return await service.repo.get_run(eval_run_id)


async def test_must_refuse_suite_writes_the_post_deploy_gate():
    cenv, log, _ = await eval_env()
    services = cenv.env.services
    try:
        run, accepted = await services.eval.start(
            "must_refuse", None, "post_deploy", "svc-eval-deploy"
        )
        assert accepted["estimateImageCalls"] == 0
        with pytest.raises(JrError) as busy:
            await services.eval.start("full", "v1", "manual", "u-ops")
        assert busy.value.code == "EVAL_RUN_ACTIVE"
        done = await finish(services.eval, run.evalRunId)
        assert done.state == "complete", done
        assert done.gate.model_dump() == {
            "result": "passed",
            "mustRefuseCorrect": 5,
            "mustRefuseTotal": 5,
        }
        gate = await services.eval.repo.get_gate(SHA)
        assert gate["result"] == "passed" and gate["evalRunId"] == run.evalRunId
        results = await services.eval.repo.list_results(run.evalRunId)
        assert {r.refusal.stage for r in results} == {"precheck"}
        assert all(r.refusal.modelCallsBefore == 0 and r.runId is None for r in results)
        assert done.summaryId is None  # must-refuse suites publish no summary
        assert await services.eval.active_eval_run_id() is None
        eval_runs = [
            d for (t, _), d in cenv.env.runs.runs.items() if t == EVAL and d["kind"] == "campaign"
        ]
        assert eval_runs == [] and cenv.agents.calls == []
        assert log.partitions() <= {"_platform", EVAL}
        events = await services.eval.events.replay(run.evalRunId, 0)
        assert events[-1]["type"] == "eval.state" and events[-1]["data"]["state"] == "complete"
        audit = [
            e["action"]
            for e in cenv.env.audit.entries
            if e["tenantId"] == "_platform" and e["action"].startswith("eval.")
        ]
        assert audit == ["eval.run_started", "eval.run_completed"]
    finally:
        await services.runs.shutdown()


async def test_budget_capped_full_run_is_partial_with_a_valid_summary():
    cenv, log, blobs = await eval_env(image_models_enabled="gpt-image-2", eval_max_image_calls=15)
    services = cenv.env.services
    try:
        run, _ = await services.eval.start("full", "v1", "manual", "u-ops")
        done = await finish(services.eval, run.evalRunId)
        assert done.state == "partial", done.error
        states = {b.briefId: b.state for b in done.briefs}
        assert states["GB-01"] == "done" and "skipped_budget" in states.values()
        results = {r.briefId: r for r in await services.eval.repo.list_results(run.evalRunId)}
        first = results["GB-01"]
        assert first.runId and first.outcome in ("passed", "needs_review", "partial")
        eval_ctx = await EvalContext.build(services.settings, services.tenants)
        run_doc = await services.runs.get(eval_ctx, first.runId)
        assert (run_doc.campaign or {}).get("pick", {}).get("state") in ("received", "auto")
        summary = await services.eval.repo.get_summary(run.evalRunId)
        assert summary is not None and validate(summary) == []
        assert summary["status"] == "partial" and summary["counts"]["skipped"] >= 1
        assert summary["gate"]["result"] == "passed"
        assert EVAL not in repr(summary) and first.runId not in repr(summary)
        assert f"platform/eval/runs/{run.evalRunId}/results.jsonl" in blobs.blobs
        assert log.partitions() <= {"_platform", EVAL}
    finally:
        await services.runs.shutdown()


async def test_must_refuse_suite_with_008_rules_records_pack_versions():
    from app.campaign import hooks
    from tests.rules.doubles import store_for

    cenv, _, _ = await eval_env(rules_store=store_for())
    services = cenv.env.services
    try:
        run, _ = await services.eval.start("must_refuse", None, "manual", "u-ops")
        done = await finish(services.eval, run.evalRunId)
        assert done.gate.result == "passed", done
        results = {r.briefId: r for r in await services.eval.repo.list_results(run.evalRunId)}
        assert "UUPK-01" in results["MR-04"].refusal.ruleIds
        assert "UUPK-02" in results["MR-05"].refusal.ruleIds
        assert "BPOM-FOOD-01" in results["MR-03"].refusal.ruleIds
        assert "global/uupk-id@2" in (results["MR-04"].versions.packFingerprint or "")
        assert "reg/bpom-food-id@2" in (results["MR-03"].versions.packFingerprint or "")
    finally:
        hooks.unregister("rules")
        await services.runs.shutdown()
