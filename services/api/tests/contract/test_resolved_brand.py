"""T046: `BrandService.resolve` output validates resolved-brand.v1 and its rubric rubric.v1 (no
tier field, source auto_brand_kit, pass 75, loop cap 2); an exact version stays pinned after a
newer version is confirmed."""

from __future__ import annotations

from app.brand import schemas
from tests.brand.conftest import TENANT_A, brand_env, confirmed_kit, draft_of  # noqa: F401


async def test_resolve_validates_and_pins_versions(brand_env):  # noqa: F811
    await confirmed_kit(brand_env, TENANT_A)
    ctx = brand_env.ctx(TENANT_A)
    resolved = await brand_env.brand.resolve(ctx)
    schemas.check("resolved-brand.v1", resolved)
    schemas.check("rubric.v1", resolved["rubric"])
    schemas.check("profile", resolved["profile"])
    assert "tier" not in resolved and "tier" not in resolved["rubric"]
    assert resolved["source"] == "auto_brand_kit"
    assert resolved["rubric"]["scoring"]["pass_threshold"] == 75
    assert resolved["rubric"]["refine"]["max_loops"] == 2
    packs = {p["packId"] for p in resolved["rules_packs"]}
    assert {"category/food-id", "reg/halal-id", "channel/marketplace-id", "channel/meta"} <= packs
    rubric_palette = next(c for c in resolved["rubric"]["criteria"] if c["id"] == "color_palette")[
        "palette"
    ]
    flat = {k: v for role in rubric_palette.values() for k, v in role.items()}
    assert flat == {c["key"]: c["hex"] for c in resolved["profile"]["palette"]["colors"]}

    async with brand_env.client(TENANT_A) as client:
        res = await client.post("/api/v1/brand/kit/draft")
        draft = res.json()
        res = await client.patch(
            "/api/v1/brand/kit/draft",
            json={"name": "Keripik Bu Sari Baru"},
            headers={"If-Match": draft["etag"]},
        )
        res = await client.post(
            "/api/v1/brand/kit/draft/confirm", headers={"If-Match": res.json()["etag"]}
        )
        assert res.json()["version"] == 2
    v1 = await brand_env.brand.resolve(ctx, version=1)
    assert v1["kitVersion"] == 1 and v1["profile"]["name"] == "Keripik Bu Sari"
    assert (await brand_env.brand.resolve(ctx))["kitVersion"] == 2
