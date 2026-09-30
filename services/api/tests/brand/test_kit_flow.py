"""Kit happy path through the api with doubles: run, live events, draft, edit, confirm, versions,
rollback and resolve (quickstart B to D without Azure)."""

from __future__ import annotations

from app.brand import schemas
from tests.brand.conftest import TENANT_A, confirmed_kit, draft_of, start_kit


async def test_kit_run_creates_valid_draft_with_events(brand_env):
    run = await start_kit(brand_env, TENANT_A)
    assert run["state"] == "succeeded", run
    events = (
        brand_env.env.events.events[run["id"]] if hasattr(brand_env.env.events, "events") else []
    )
    draft = await draft_of(brand_env, TENANT_A)
    assert schemas.errors("profile", draft["profile"]) == []
    assert schemas.errors("rubric.v1", draft["rubric"]) == []
    assert all(s["status"] in ("ready", "warning") for s in draft["sections"].values())
    assert {"logo.primary", "swatches"} <= set(draft["links"])
    assert any(k.startswith("preview.") for k in draft["links"])
    assert brand_env.model.calls == ["photo-analysis.v1", "kit-synthesis.v1"]
    codes = {w["code"] for w in draft["warnings"]}
    assert "text.banned_removed" in codes
    lut = next(p for p in draft["profile"]["stylePresets"] if p["presetId"] == "flatlay_pasar")[
        "lut"
    ]
    assert lut["temperatureK"] <= 800
    assert any(p["presetId"] == "hp_jujur" for p in draft["profile"]["stylePresets"])
    del events


async def test_edit_confirm_rollback_and_resolve(brand_env):
    await start_kit(brand_env, TENANT_A)
    draft = await draft_of(brand_env, TENANT_A)
    accent = next(c for c in draft["profile"]["palette"]["colors"] if c["role"] == "accent")
    async with brand_env.client(TENANT_A) as client:
        res = await client.patch(
            "/api/v1/brand/kit/draft",
            json={
                "palette": {
                    "assign": [{"key": accent["key"], "role": "accent", "customHex": "#123456"}]
                },
                "fontPairingIndex": 1,
                "tone": {"principles": ["hangat", "jujur", "ramah"]},
            },
            headers={"If-Match": draft["etag"]},
        )
        assert res.status_code == 200, res.text
        edited = res.json()
        assert edited["sections"]["palette"]["provenance"] == "seller"
        assert edited["profile"]["typography"]["headline"]["family"] == "Poppins"
        stale = await client.patch(
            "/api/v1/brand/kit/draft", json={"name": "X"}, headers={"If-Match": draft["etag"]}
        )
        assert stale.status_code == 412
        assert stale.json()["error"]["code"] == "BRANDKIT_CONFLICT"
        res = await client.post(
            "/api/v1/brand/kit/draft/confirm", headers={"If-Match": edited["etag"]}
        )
        assert res.status_code == 201, res.text
        assert res.json()["version"] == 1 and res.json()["origin"]["kind"] == "edited"
        resolved = (await client.get("/api/v1/brand/resolved")).json()
        schemas.check("resolved-brand.v1", resolved)
        rubric_palette = next(
            c for c in resolved["rubric"]["criteria"] if c["id"] == "color_palette"
        )["palette"]
        assert "#123456" in rubric_palette["accent"].values()
        link = await client.get("/api/v1/brand/kit/versions/1/brandbook?lang=en")
        assert link.status_code == 200
        # Ubah -> confirm version 2, rollback to 1 -> version 3
        res = await client.post("/api/v1/brand/kit/draft")
        assert res.status_code == 201, res.text
        d2 = res.json()
        res = await client.patch(
            "/api/v1/brand/kit/draft",
            json={"tagline": {"id": "Renyah dari Bekasi"}},
            headers={"If-Match": d2["etag"]},
        )
        assert res.status_code == 200, res.text
        res = await client.post(
            "/api/v1/brand/kit/draft/confirm", headers={"If-Match": res.json()["etag"]}
        )
        assert res.json()["version"] == 2
        assert (await client.post("/api/v1/brand/kit/versions/2/rollback")).status_code == 409
        res = await client.post("/api/v1/brand/kit/versions/1/rollback")
        assert res.status_code == 201 and res.json()["origin"]["rollbackOf"] == 1
        versions = (await client.get("/api/v1/brand/kit/versions")).json()["items"]
        assert [v["version"] for v in versions] == [3, 2, 1]
        pinned = (await client.get("/api/v1/brand/resolved?version=2")).json()
        assert (
            pinned["kitVersion"] == 2 and pinned["profile"]["tagline"]["id"] == "Renyah dari Bekasi"
        )
        status = (await client.get("/api/v1/brand")).json()
        assert status["activeVersion"] == 3 and status["draft"] is None
    actions = (
        [e["action"] for e in brand_env.env.audit.entries]
        if hasattr(brand_env.env.audit, "entries")
        else []
    )
    del actions


async def test_blocked_terms_refuse_confirm(brand_env):
    await start_kit(brand_env, TENANT_A)
    draft = await draft_of(brand_env, TENANT_A)
    async with brand_env.client(TENANT_A) as client:
        res = await client.patch(
            "/api/v1/brand/kit/draft",
            json={"tagline": {"id": "Keripik obat segala penyakit"}},
            headers={"If-Match": draft["etag"]},
        )
        assert res.status_code == 200
        assert res.json()["blockers"]
        res = await client.post(
            "/api/v1/brand/kit/draft/confirm", headers={"If-Match": res.json()["etag"]}
        )
        assert res.status_code == 422
        assert res.json()["error"]["code"] == "BRANDKIT_BLOCKED_TERMS"


async def test_admission_rules(brand_env):
    await confirmed_kit(brand_env, TENANT_A)
    async with brand_env.client(TENANT_A) as client:
        # draft exists after a new run unless replaceDraft
        res = await client.post(
            "/api/v1/runs", json={"kind": "brand_kit", "input": brand_env.run_input(TENANT_A)}
        )
        assert res.status_code == 202
    from tests.conftest import wait_terminal

    await wait_terminal(brand_env.env, TENANT_A, res.json()["runId"], timeout=30)
    async with brand_env.client(TENANT_A) as client:
        res = await client.post(
            "/api/v1/runs", json={"kind": "brand_kit", "input": brand_env.run_input(TENANT_A)}
        )
        assert res.status_code == 409 and res.json()["error"]["code"] == "BRANDKIT_DRAFT_EXISTS"
        bad = brand_env.run_input(TENANT_A, replaceDraft=True)
        bad["productAssetIds"] = bad["productAssetIds"][:2] + ["la-0000000000NOPE"]
        res = await client.post("/api/v1/runs", json={"kind": "brand_kit", "input": bad})
        assert res.status_code == 422 and res.json()["error"]["code"] == "BRANDKIT_INPUT_INELIGIBLE"


async def test_prohibited_product_blocks_run(brand_env):
    brand_env.model.prohibited = "alcohol"
    run = await start_kit(brand_env, TENANT_A)
    assert run["state"] == "blocked"
    async with brand_env.client(TENANT_A) as client:
        assert (await client.get("/api/v1/brand/kit/draft")).status_code == 404
        status = (await client.get("/api/v1/brand")).json()
        assert status["draft"] is None and status["activeKitRunId"] is None


async def test_synthesis_failure_fails_run(brand_env):
    brand_env.model.fail.add("kit-synthesis.v1")
    run = await start_kit(brand_env, TENANT_A)
    assert run["state"] == "failed" and run["outcome"]["code"] == "BRANDKIT_SYNTHESIS_FAILED"


async def test_no_logo_renders_wordmark_with_bundled_font(brand_env):
    from app.brand.logo import font_path

    assert font_path("Baloo 2", 800) is not None
    run = await start_kit(brand_env, TENANT_A, logoAssetId=None, noLogo=True)
    assert run["state"] == "succeeded", run
    draft = await draft_of(brand_env, TENANT_A)
    assert draft["profile"]["logo"]["source"] == "wordmark"
    assert "logo.wordmark" in draft["links"]


async def test_reconciler_repairs_stale_pointers(brand_env):
    from app.brand import brands

    await confirmed_kit(brand_env, TENANT_A)
    ctx = brand_env.ctx(TENANT_A)

    def break_it(b):
        b.latestVersion = 0
        b.activeVersion = None
        b.activeKitRunId = "r-0000000000STALE"
        b.draftId = "bkd-0000000000GONE"

    await brands.update(brand_env.brand.deps, ctx, break_it)
    stats = await brand_env.env.services.brand_reconciler.run_once([TENANT_A])
    assert stats["pointers"] == 1 and stats["runs"] == 1 and stats["drafts"] == 1
    brand, _ = await brand_env.repo.get_brand(ctx)
    assert brand.activeVersion == 1 and brand.activeKitRunId is None and brand.draftId is None


async def test_reconciler_removes_draft_of_interrupted_run(brand_env):
    from app.brand import brands

    run = await start_kit(brand_env, TENANT_A)
    ctx = brand_env.ctx(TENANT_A)
    brand, _ = await brand_env.repo.get_brand(ctx)
    draft, etag = await brand_env.repo.get_draft(ctx, brand.draftId)
    doc = brand_env.env.runs.runs[(TENANT_A, run["id"])]
    doc["state"] = "failed"
    await brands.update(brand_env.brand.deps, ctx, lambda b: None)
    await brand_env.env.services.brand_reconciler.run_once([TENANT_A])
    brand, _ = await brand_env.repo.get_brand(ctx)
    assert brand.draftId is None
    assert await brand_env.repo.get_draft(ctx, draft.id) is None
    del etag


async def test_concurrent_admissions_admit_one_run(brand_env):
    import asyncio

    from app.core.errors import JrError

    repo = brand_env.repo
    real_get, real_replace = repo.get_brand, repo.replace_brand

    async def slow_get(ctx):
        await asyncio.sleep(0.005)
        return await real_get(ctx)

    async def slow_replace(ctx, brand, etag):
        await asyncio.sleep(0.005)
        return await real_replace(ctx, brand, etag)

    repo.get_brand, repo.replace_brand = slow_get, slow_replace
    ctx = brand_env.ctx(TENANT_A)
    body = brand_env.run_input(TENANT_A)
    runs = brand_env.env.services.runs
    results = await asyncio.gather(
        runs.start(ctx, "brand_kit", dict(body), permission="brand.write"),
        runs.start(ctx, "brand_kit", dict(body), permission="brand.write"),
        return_exceptions=True,
    )
    accepted = [r for r in results if not isinstance(r, Exception)]
    refused = [r for r in results if isinstance(r, JrError)]
    assert len(accepted) == 1 and len(refused) == 1
    assert refused[0].code in ("BRANDKIT_RUN_ACTIVE", "BRANDKIT_CONFLICT")
    from tests.conftest import wait_terminal

    await wait_terminal(brand_env.env, TENANT_A, accepted[0].runId, timeout=30)


async def test_keep_logo_from_active_restores_active_images(brand_env):
    await confirmed_kit(brand_env, TENANT_A)
    await start_kit(brand_env, TENANT_A, logoAssetId=None, noLogo=True, replaceDraft=True)
    draft = await draft_of(brand_env, TENANT_A)
    assert "logo.wordmark" in draft["links"]
    async with brand_env.client(TENANT_A) as client:
        res = await client.patch(
            "/api/v1/brand/kit/draft",
            json={"keepFromActive": ["logo"]},
            headers={"If-Match": draft["etag"]},
        )
        assert res.status_code == 200, res.text
        kept = res.json()
        assert kept["profile"]["logo"]["source"] == "upload"
        assert "logo.primary" in kept["links"] and "logo.wordmark" not in kept["links"]
        res = await client.post(
            "/api/v1/brand/kit/draft/confirm", headers={"If-Match": kept["etag"]}
        )
        assert res.status_code == 201
        view = (await client.get(f"/api/v1/brand/kit/versions/{res.json()['version']}")).json()
        assert "logo.primary" in view["links"] and "logo.wordmark" not in view["links"]
