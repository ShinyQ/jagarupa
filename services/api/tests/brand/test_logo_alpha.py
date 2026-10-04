"""Transparent logos keep their own alpha (no segmentation), and a draft can swap its logo for
another library logo without a kit run (`BrandService.replace_draft_logo`)."""

from __future__ import annotations

import io

import pytest
from PIL import Image, ImageDraw

from app.brand import logo as logo_mod
from app.brand.models import BlobRef
from app.core.errors import JrError
from tests.brand.conftest import TENANT_A, confirmed_kit
from tests.library.conftest import seed_asset

RULES = {"alphaThreshold": 128, "padPct": 8, "minShortEdgePx": 100}


class FullMask:
    """A segmenter that marks everything as foreground (what rembg does to a badge)."""

    def __init__(self) -> None:
        self.calls = 0

    async def mask(self, image: Image.Image) -> Image.Image:
        self.calls += 1
        return Image.new("L", image.size, 255)


def ring_logo(size: int = 512) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((16, 16, size - 16, size - 16), outline=(179, 38, 30, 255), width=40)
    d.rectangle((size // 3, size // 2 - 20, 2 * size // 3, size // 2 + 20), fill=(179, 38, 30, 255))
    return img


def png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


async def test_transparent_logo_keeps_its_alpha():
    seg = FullMask()
    result = await logo_mod.clean(ring_logo(), seg, RULES)
    assert seg.calls == 0 and not result.segmented
    assert result.rgba is not None
    mono = Image.open(io.BytesIO(logo_mod.variants(result.rgba, "#202020")["monoWhite"]))
    w, h = mono.size
    assert mono.getpixel((w // 2, h // 4))[3] == 0  # open interior stays open
    assert mono.getpixel((w // 2, h // 2))[3] == 255  # the mark itself


async def test_opaque_logo_still_uses_the_segmenter():
    seg = FullMask()
    flat = Image.new("RGB", (512, 512), (240, 230, 200))
    result = await logo_mod.clean(flat, seg, RULES)
    assert seg.calls == 1 and result.segmented


async def test_replace_draft_logo_publishes_transparent_variants(brand_env):
    await confirmed_kit(brand_env, TENANT_A)
    lib, ctx = brand_env.lib, brand_env.ctx(TENANT_A)
    asset = await seed_asset(lib, TENANT_A, category="logo", product_name=None)
    asset.files.working = await lib.blobs.put(
        lib.ctx(TENANT_A),
        "library",
        f"library/{asset.id}/working.png",
        png(ring_logo()),
        "image/png",
    )
    await lib.repo.replace_asset(lib.ctx(TENANT_A), asset)

    svc = brand_env.brand
    draft = await svc.create_draft_from_active(ctx)
    with pytest.raises(JrError) as stale:
        await svc.replace_draft_logo(ctx, asset.id, '"stale"')
    assert stale.value.code == "BRANDKIT_CONFLICT"
    product = brand_env.seeded[TENANT_A]["products"][0]
    with pytest.raises(JrError) as bad:
        await svc.replace_draft_logo(ctx, product, draft.etag)
    assert bad.value.code == "BRANDKIT_INPUT_INELIGIBLE"

    view = await svc.replace_draft_logo(ctx, asset.id, draft.etag)
    assert view.profile["logo"]["assetId"] == asset.id
    assert view.sections["logo"].provenance == "seller"
    summary = await svc.confirm_draft(ctx, view.etag)
    assert summary.version == 2

    version = await brand_env.repo.get_version(ctx, view.brandId, 2)
    assert version.profile["logo"]["assetId"] == asset.id
    assert set(version.files["logo"]) == {"primary", "onDark", "monoWhite", "monoBlack"}
    ref = BlobRef.model_validate(version.files["logo"]["monoBlack"])
    mono = Image.open(io.BytesIO(await brand_env.blobs.get(ctx, ref)))
    w, h = mono.size
    assert mono.getpixel((w // 2, h // 4))[3] == 0
    assert mono.getpixel((w // 2, h // 2))[3] == 255
