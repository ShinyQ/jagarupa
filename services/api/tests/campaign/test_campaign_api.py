"""T022, T025, T026, T043, T064 (FR-002 to FR-012, FR-038 to FR-041, FR-050, FR-051, FR-072):
campaign options, estimate and pre-check shapes, run detail, pick, reason chips and candidate links
through the api. Seeded campaign runs stand in for engine output (no agent or image call)."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from app.campaign.models import new_id
from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID
from app.core.ids import iso
from app.runs.models import Run, RunCredits
from tests.campaign.conftest import TENANT_A, TENANT_B, CampaignEnv
from tests.campaign.doubles import rgba_cutout

REPO = Path(__file__).resolve().parents[4]
EXAMPLES = REPO / "contracts" / "events" / "examples"
PRESETS = [
    {"presetId": "pagi_di_warung", "default": True},
    {"presetId": "hp_jujur", "default": False},
    {"presetId": "kertas_polos", "default": False},
]


def example_data(name: str) -> dict[str, Any]:
    return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))["data"]


async def seed_campaign_run(
    cenv: CampaignEnv,
    tenant_id: str = TENANT_A,
    *,
    state: str = "succeeded",
    candidates: int = 4,
    spacing_s: float = 30.0,
    with_events: bool = True,
) -> dict[str, Any]:
    """A campaign run as the engine leaves it: run document, brand snapshot, candidate docs and
    blobs, copy and result docs and the recorded events (spaced `spacing_s` apart)."""
    env = cenv.env
    ctx = cenv.ctx(tenant_id)
    run_id = f"r-{new_id('x')[2:]}"
    start = datetime(2026, 10, 12, 3, 15, tzinfo=UTC)
    run = Run(
        id=run_id,
        tenantId=tenant_id,
        kind="campaign",
        input=cenv.brief(tenant_id),
        requestedBy=ctx.user_id,
        state=state,  # type: ignore[arg-type]
        credits=RunCredits(estimated=4, reserved=4, actual=4 if state == "succeeded" else 0),
        createdAt=iso(start),
        startedAt=iso(start),
        endedAt=iso(start + timedelta(minutes=3)) if state == "succeeded" else None,
    )
    run.campaign = {  # type: ignore[attr-defined]
        "profile": {
            "loopCap": 2,
            "nDefault": 4,
            "nChosen": candidates,
            "draftQuality": "low",
            "finalQuality": "medium",
            "pickTimeoutS": 600,
        },
        "pick": {"state": "none"},
    }
    await env.runs.create(ctx, run)
    await cenv.repo.put_doc(
        ctx,
        {
            "id": new_id("brand_snapshot"),
            "type": "campaign_brand_snapshot",
            "runId": run_id,
            "brandId": f"b-{tenant_id}",
            "presets": PRESETS,
        },
    )
    cand_ids = []
    for index in range(candidates):
        cid = new_id("candidate")
        ref = await cenv.storage.put_candidate(ctx, run_id, cid, rgba_cutout(), "image/png")
        await cenv.repo.put_doc(
            ctx,
            {
                "id": cid,
                "type": "campaign_candidate",
                "runId": run_id,
                "index": index,
                "loop": 0,
                "stage": "draft",
                "path": "edit_mask",
                "shotSpec": {"presetId": PRESETS[index % len(PRESETS)]["presetId"]},
                "composite": {"cutoutId": "la-x", "box": [0, 0, 1, 1]},
                "workingRef": ref,
                "status": "picked" if index == 1 and state == "succeeded" else "ready",
                "verdicts": [],
                "chips": [],
            },
        )
        cand_ids.append(cid)
    copy_id = new_id("copy")
    await cenv.repo.put_doc(
        ctx,
        {
            "id": copy_id,
            "type": "campaign_copy",
            "runId": run_id,
            "candidateId": cand_ids[1] if len(cand_ids) > 1 else cand_ids[0],
            "languages": {
                "id": {
                    "headline": "Sambal pedas",
                    "caption": "Pedas level 5.",
                    "cta": "Pesan",
                    "hashtags": ["#sambal"],
                    "placeholders": [],
                }
            },
            "register": "santai_umkm",
            "disclaimers": [],
            "flags": [],
            "rewrites": 0,
            "checks": {"words": 3},
        },
    )
    result = {
        **example_data("run.succeeded.campaign")["result"],
        "candidateId": cand_ids[-1],
        "pickedCandidateId": cand_ids[1] if len(cand_ids) > 1 else cand_ids[0],
        "copyId": copy_id,
    }
    if with_events:
        sequence: list[tuple[str, dict[str, Any]]] = [
            ("run.accepted", {"kind": "campaign", "state": "queued", "estimatedCredits": 4}),
            ("run.started", {"state": "running"}),
            ("run.progress", example_data("run.progress")),
            ("agent.step", example_data("agent.step")),
        ]
        for index, cid in enumerate(cand_ids):
            data = {
                **example_data("candidate.ready"),
                "candidateId": cid,
                "index": index,
                "ref": f"runs/{run_id}/candidates/{cid}.png",
            }
            sequence.append(("candidate.ready", data))
        sequence.append(
            (
                "pick.requested",
                {**example_data("pick.requested"), "candidateIds": cand_ids, "n": len(cand_ids)},
            )
        )
        if state == "succeeded":
            sequence.append(
                (
                    "run.succeeded",
                    {
                        "state": "succeeded",
                        "credits": {"reserved": 4, "actual": 4, "refunded": 0},
                        "result": result,
                    },
                )
            )
        for seq, (event_type, data) in enumerate(sequence, start=1):
            await env.events.create(
                {
                    "id": f"{run_id}:{seq}",
                    "docType": "run_event",
                    "type": event_type,
                    "runId": run_id,
                    "tenantId": tenant_id,
                    "seq": seq,
                    "v": 1,
                    "ts": iso(start + timedelta(seconds=spacing_s * max(0, seq - 2))),
                    "data": data,
                }
            )
    return {"runId": run_id, "candidates": cand_ids, "copyId": copy_id, "result": result}


# Options, estimate, pre-check ---------------------------------------------------------------


async def test_options_shape(campaign_env):
    async with campaign_env.client() as client:
        res = await client.get("/api/v1/campaigns/options")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["brandReady"] is True
    assert body["nDefault"] == 4 and 1 <= body["loopCap"] <= 2
    assert body["languages"] == ["id", "en"]
    assert {"productSkuClusterId", "goal", "channels", "languages"} <= set(
        body["fields"]["required"]
    )
    assert {g["id"] for g in body["goals"]} == {"promo", "new_product", "occasion"}
    modes = {c["id"]: c["generationMode"] for c in body["channels"]}
    assert modes["shopee_main"] == "cutout_on_white" and modes["ig_feed_4x5"] == "generate"
    [product] = [
        p for p in body["products"] if p["skuClusterId"] == campaign_env.products[TENANT_A]["sku"]
    ]
    assert product["skuClusterId"] == campaign_env.products[TENANT_A]["sku"]
    assert product["cutoutReady"] is True and product["notReadyReason"] is None
    assert product["halalDisplayAllowed"] is False and product["registrations"] == []
    assert sum(p["isDefault"] for p in body["presets"]) == 1
    assert all(p["labelKey"].startswith("brand.preset.") for p in body["presets"])
    assert len(body["chips"]) == 7
    assert "tenantId" not in res.text and TENANT_A not in res.text


async def test_estimate_shape_and_non_generative(campaign_env):
    async with campaign_env.client() as client:
        res = await client.post(
            "/api/v1/campaigns/estimate",
            json={"goal": "promo", "channels": ["ig_feed_4x5"], "languages": ["id"]},
        )
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["n"] in (1, 2, 4) and body["skipsGeneration"] is False
        assert body["estimates"] and {"engineId", "credits", "idr"} <= set(body["estimates"][0])
        res = await client.post(
            "/api/v1/campaigns/estimate",
            json={"goal": "promo", "channels": ["shopee_main"], "languages": ["id"]},
        )
        assert res.status_code == 200
        assert res.json()["skipsGeneration"] is True and res.json()["estimates"] == []
        res = await client.post(
            "/api/v1/campaigns/estimate",
            json={"goal": "promo", "channels": ["nope_channel"], "languages": ["id"]},
        )
        assert res.status_code == 422
        res = await client.post(
            "/api/v1/campaigns/estimate",
            json={
                "goal": "promo",
                "channels": ["ig_feed_4x5"],
                "languages": ["id"],
                "tenantId": TENANT_B,
            },
        )
        assert res.status_code == 422


async def test_estimate_reduces_n_on_credits(campaign_env):
    # Tenant A has 20 credits; a costly plan reduces N and says why (FR-038).
    ledger = campaign_env.env.ledger
    ctx = campaign_env.env.ctx(TENANT_A)
    balance, version = ledger.balances[TENANT_A]
    ledger.balances[TENANT_A] = ({**balance, "available": 1}, version)
    async with campaign_env.client() as client:
        res = await client.post(
            "/api/v1/campaigns/estimate",
            json={"goal": "promo", "channels": ["ig_feed_4x5"], "languages": ["id"]},
        )
    assert res.status_code == 200
    body = res.json()
    assert body["n"] == 1 and body["nReason"] == "credits"
    assert ctx.tenant_id == TENANT_A


async def test_precheck_findings(campaign_env):
    async with campaign_env.client() as client:
        ok = await client.post(
            "/api/v1/campaigns/precheck",
            json={
                "goal": "promo",
                "channels": ["ig_feed_4x5"],
                "languages": ["id"],
                "claims": ["pedas level 5"],
            },
        )
        assert ok.status_code == 200
        body = ok.json()
        # 008 extends the result additively (PrecheckResultV8).
        assert {k: body[k] for k in ("findings", "canStart", "confirmRequired")} == {
            "findings": [],
            "canStart": True,
            "confirmRequired": [],
        }
        assert body["packVersions"] == [] and len(body["rulesFingerprint"]) == 16
        bad = await client.post(
            "/api/v1/campaigns/precheck",
            json={
                "goal": "promo",
                "channels": ["ig_feed_4x5"],
                "languages": ["id"],
                "productSkuClusterId": campaign_env.products[TENANT_A]["sku"],
                "claims": ["Garansi uang kembali 100%", "menyembuhkan asam urat"],
            },
        )
    body = bad.json()
    assert bad.status_code == 200 and body["canStart"] is False
    rules = {f["ruleId"]: f for f in body["findings"]}
    assert {"CLM-RETURN-01", "CLM-HEALTH-01"} <= set(rules)
    assert rules["CLM-RETURN-01"]["severity"] == "BLOCKER"
    assert rules["CLM-RETURN-01"]["field"] == "claims"


# Detail, pick, chips, links ------------------------------------------------------------------


async def test_detail_of_finished_run(campaign_env):
    seeded = await seed_campaign_run(campaign_env)
    async with campaign_env.client() as client:
        res = await client.get(f"/api/v1/runs/{seeded['runId']}/campaign")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["kind"] == "campaign" and body["eventsAvailable"] is True
    assert body["profile"] == {
        "loopCap": 2,
        "n": 4,
        "draftQuality": "low",
        "finalQuality": "medium",
        "pickTimeoutS": 600,
    }
    assert [c["candidateId"] for c in body["candidates"]] == seeded["candidates"]
    assert body["candidates"][0]["presetId"] == "pagi_di_warung"
    assert body["candidates"][0]["composited"] is True
    assert body["copy"]["copyId"] == seeded["copyId"] and "checks" not in body["copy"]
    assert body["result"]["resultId"] == seeded["result"]["resultId"]
    assert body["pick"]["state"] == "none" and body["replayOf"] is None
    assert body["brief"]["productSkuClusterId"] == campaign_env.products[TENANT_A]["sku"]
    assert TENANT_A not in res.text


async def test_detail_after_event_expiry(campaign_env):
    seeded = await seed_campaign_run(campaign_env)
    campaign_env.env.events.expire(seeded["runId"])
    campaign_env.env.services.events._terminal.pop(seeded["runId"], None)
    async with campaign_env.client() as client:
        body = (await client.get(f"/api/v1/runs/{seeded['runId']}/campaign")).json()
    assert body["eventsAvailable"] is False and len(body["candidates"]) == 4


async def test_pick_once_while_awaited(campaign_env):
    seeded = await seed_campaign_run(campaign_env, state="running")
    run_id, cands = seeded["runId"], seeded["candidates"]
    async with campaign_env.client() as client:
        res = await client.post(f"/api/v1/runs/{run_id}/pick", json={"candidateId": cands[0]})
        assert res.status_code == 409 and res.json()["error"]["code"] == "PICK_NOT_AWAITED"
        expires = iso(datetime.now(UTC) + timedelta(minutes=10))
        gate = campaign_env.deps.pick_gates.open(TENANT_A, run_id, cands, expires)
        detail = (await client.get(f"/api/v1/runs/{run_id}/campaign")).json()
        assert detail["pick"] == {"state": "awaiting", "candidateId": None, "expiresAt": expires}
        res = await client.post(
            f"/api/v1/runs/{run_id}/pick",
            json={"candidateId": "cand-01JAGARUPACAND00099"},
        )
        assert res.status_code == 404 and res.json()["error"]["code"] == "CANDIDATE_NOT_FOUND"
        res = await client.post(
            f"/api/v1/runs/{run_id}/pick",
            json={
                "candidateId": cands[2],
                "chips": [
                    {"candidateId": cands[2], "chip": "ini_bagus"},
                    {"candidateId": cands[0], "chip": "terlalu_ai"},
                ],
            },
        )
        assert res.status_code == 202, res.text
        outcome = await gate.wait(1)
        assert outcome.candidate_id == cands[2] and len(outcome.chips) == 2
        again = await client.post(f"/api/v1/runs/{run_id}/pick", json={"candidateId": cands[1]})
        assert again.status_code == 409
    ctx = campaign_env.ctx(TENANT_A)
    doc = await campaign_env.repo.get_doc(ctx, cands[2], "campaign_candidate")
    assert doc["chips"] == ["ini_bagus"]
    pref, _ = await campaign_env.repo.get_preference(ctx, f"b-{TENANT_A}")
    assert pref["chipCounts"]["kertas_polos"]["ini_bagus"] == 1
    weights = pref["weights"]
    assert abs(sum(weights.values()) - 1.0) < 1e-3 and min(weights.values()) >= 0.1 - 1e-6
    assert weights["kertas_polos"] > weights["hp_jujur"]
    audits = [a for a in campaign_env.env.audit.entries if a["action"] == "campaign.pick"]
    assert len(audits) == 1


async def test_chips_after_pick_idempotent(campaign_env):
    seeded = await seed_campaign_run(campaign_env)
    run_id, cands = seeded["runId"], seeded["candidates"]
    body = {"chips": [{"candidateId": cands[0], "chip": "warna_norak"}]}
    async with campaign_env.client() as client:
        assert (await client.post(f"/api/v1/runs/{run_id}/chips", json=body)).status_code == 204
        assert (await client.post(f"/api/v1/runs/{run_id}/chips", json=body)).status_code == 204
        bad = {"chips": [{"candidateId": "cand-01JAGARUPACAND00099", "chip": "warna_norak"}]}
        res = await client.post(f"/api/v1/runs/{run_id}/chips", json=bad)
        assert res.status_code == 404
        res = await client.post(
            f"/api/v1/runs/{run_id}/chips",
            json={"chips": [{"candidateId": cands[0], "chip": "bukan_chip"}]},
        )
        assert res.status_code == 422
    ctx = campaign_env.ctx(TENANT_A)
    pref, _ = await campaign_env.repo.get_preference(ctx, f"b-{TENANT_A}")
    assert pref["chipCounts"] == {"pagi_di_warung": {"warna_norak": 1}}
    assert pref["chipLog"][0]["runId"] == run_id and pref["chipLog"][0]["candidateId"] == cands[0]


async def test_candidate_link(campaign_env):
    seeded = await seed_campaign_run(campaign_env)
    run_id, cands = seeded["runId"], seeded["candidates"]
    async with campaign_env.client() as client:
        res = await client.get(f"/api/v1/runs/{run_id}/candidates/{cands[0]}/link")
        assert res.status_code == 200
        assert set(res.json()) == {"url", "expiresAt"} and cands[0] in res.json()["url"]
        other = await seed_campaign_run(campaign_env)
        res = await client.get(f"/api/v1/runs/{run_id}/candidates/{other['candidates'][0]}/link")
        assert res.status_code == 404


async def test_demo_session_policy(campaign_env):
    """Demo: estimate and pre-check allowed; chips and pins refused; pick chips dropped."""
    demo = campaign_env.env.client_for(DEMO_TENANT_ID, DEMO_USER_ID, demo=True)
    async with demo as client:
        res = await client.post(
            "/api/v1/campaigns/estimate",
            json={"goal": "promo", "channels": ["ig_feed_4x5"], "languages": ["id"]},
        )
        assert res.status_code == 200, res.text
        res = await client.post(
            "/api/v1/campaigns/precheck",
            json={"goal": "promo", "channels": ["ig_feed_4x5"], "languages": ["id"]},
        )
        assert res.status_code == 200
        run = "r-01JAGARUPARUN00006A"
        chips = {"chips": [{"candidateId": "cand-01JAGARUPACAND00001", "chip": "ini_bagus"}]}
        res = await client.post(f"/api/v1/runs/{run}/chips", json=chips)
        assert res.status_code == 403 and res.json()["error"]["code"] == "DEMO_READ_ONLY"
        res = await client.post("/api/v1/campaigns/replays", json={"runId": run})
        assert res.status_code == 403 and res.json()["error"]["code"] == "DEMO_READ_ONLY"
        res = await client.delete("/api/v1/campaigns/replays/rp-01JAGARUPAREPLAY0001")
        assert res.status_code == 403
        res = await client.post(
            f"/api/v1/runs/{run}/pick", json={"candidateId": "cand-01JAGARUPACAND00001"}
        )
        assert res.status_code == 404  # allowed through the demo gate, run not found


async def test_demo_pick_drops_chips(campaign_env):
    from app.tenancy.context import TenantContext
    from app.tenancy.models import Tenant

    seeded = await seed_campaign_run(campaign_env, state="running")
    run_id, cands = seeded["runId"], seeded["candidates"]
    tenant = Tenant.model_validate(campaign_env.env.tenants.tenants[TENANT_A])
    demo_ctx = TenantContext.for_member(tenant, "u-demo", ["owner"], True, "req")
    gate = campaign_env.deps.pick_gates.open(TENANT_A, run_id, cands, iso())
    service = campaign_env.env.services.campaign
    await service.pick(demo_ctx, run_id, cands[0], [{"candidateId": cands[0], "chip": "ini_bagus"}])
    outcome = await gate.wait(1)
    assert outcome.candidate_id == cands[0] and outcome.chips == []
    doc = await campaign_env.repo.get_doc(
        campaign_env.ctx(TENANT_A), cands[0], "campaign_candidate"
    )
    assert doc["chips"] == []
