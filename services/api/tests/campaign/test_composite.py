"""Composite-back tests (T033, T047, FR-034, FR-035)."""

from __future__ import annotations

import io
import time

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter

from app.campaign import composite as cp

SIZE = (1088, 1920)


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def make_cutout(w: int = 400, h: int = 560, seed: int = 3) -> bytes:
    """A textured product (noise inside a rounded bottle shape) with a soft 1 px alpha edge."""
    rng = np.random.default_rng(seed)
    rgb = rng.integers(0, 256, size=(h, w, 3), dtype=np.uint8)
    shape = Image.new("L", (w, h), 0)
    ImageDraw.Draw(shape).rounded_rectangle([20, 10, w - 20, h - 10], radius=60, fill=255)
    alpha = shape.filter(ImageFilter.GaussianBlur(0.8))
    img = Image.fromarray(rgb, "RGB").convert("RGBA")
    img.putalpha(alpha)
    return _png(img)


def make_scene(color: tuple[int, int, int] = (180, 150, 110)) -> bytes:
    rng = np.random.default_rng(9)
    base = np.full((SIZE[1], SIZE[0], 3), color, dtype=np.int16)
    base += rng.integers(-20, 21, size=base.shape, dtype=np.int16)
    return _png(Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB"))


def decode(data: bytes) -> np.ndarray:
    return np.asarray(Image.open(io.BytesIO(data)).convert("RGB"))


def core_mask(cutout: bytes, erode: int) -> np.ndarray:
    alpha = Image.open(io.BytesIO(cutout)).getchannel("A")
    full = alpha.point(lambda v: 255 if v == 255 else 0)
    return np.asarray(full.filter(ImageFilter.MinFilter(2 * erode + 1))) > 127


def test_placement_box_keeps_aspect_and_frame() -> None:
    x, y, w, h = cp.placement_box(SIZE, "right_third", 0.45, (400, 560))
    assert h == round(1920 * 0.45)
    assert abs(w / h - 400 / 560) < 0.01
    assert 0 <= x and x + w <= SIZE[0] and 0 <= y and y + h <= SIZE[1]
    assert x + w / 2 > SIZE[0] / 2
    lx, ly, lw, lh = cp.placement_box(SIZE, "lower_left", 0.3, (400, 560))
    assert ly + lh <= SIZE[1] and ly > SIZE[1] / 2 and lx + lw / 2 < SIZE[0] / 2


def test_build_canvas_mask_protects_product() -> None:
    cutout = make_cutout()
    box = (300, 700, 400, 560)
    canvas_png, mask_png = cp.build_canvas(cutout, SIZE, box)
    canvas = Image.open(io.BytesIO(canvas_png))
    mask = Image.open(io.BytesIO(mask_png))
    assert canvas.size == SIZE and mask.size == SIZE and mask.mode == "RGBA"
    a = np.asarray(mask.getchannel("A"))
    assert a[0, 0] == 0  # editable scene
    assert a[700 + 280, 300 + 200] == 255  # protected product
    assert a[700 + 280, 300 + 18] == 255  # 2 px dilation beyond the silhouette edge at x=20
    assert np.asarray(canvas)[5, 5].tolist() == [128, 128, 128]


@pytest.mark.parametrize("code_shadow", [False, True])
def test_core_pixels_equal_cutout(code_shadow: bool) -> None:
    cutout = make_cutout()
    box = (500, 900, 400, 560)
    out, record = cp.composite_back(
        make_scene(), cutout, box, code_shadow=code_shadow, light_source="window_left"
    )
    result = decode(out)
    src = np.asarray(Image.open(io.BytesIO(cutout)).convert("RGB"))
    core = core_mask(cutout, 3)
    region = result[900 : 900 + 560, 500 : 500 + 400]
    assert core.sum() > 100_000
    assert np.array_equal(region[core], src[core])
    assert record["box"] == [500, 900, 400, 560]
    assert record["featherPx"] == 2 and record["coreErodePx"] == 3
    assert record["shadowSource"] == ("code" if code_shadow else "model")
    assert record["colorMatch"]["method"] == "reinhard_edge"
    assert record["colorMatch"]["ringPx"] == 6 and record["colorMatch"]["deltaECap"] == 6.0
    assert record["colorMatch"]["applied"] is True
    assert set(record) == {"box", "scale", "featherPx", "coreErodePx", "shadowSource", "colorMatch"}


def test_scene_outside_product_is_kept_without_code_shadow() -> None:
    scene = make_scene()
    out, _ = cp.composite_back(scene, make_cutout(), (500, 900, 400, 560))
    result, original = decode(out), decode(scene)
    assert np.array_equal(result[:800], original[:800])
    assert np.array_equal(result[:, :480], original[:, :480])


def test_edge_color_match_capped() -> None:
    cutout = make_cutout()
    out, _ = cp.composite_back(
        make_scene((20, 200, 40)), cutout, (500, 900, 400, 560), core_erode_px=8, ring_px=10
    )
    result = decode(out).astype(np.float64)
    img = Image.open(io.BytesIO(cutout))
    src = np.asarray(img.convert("RGB")).astype(np.float64)
    alpha = np.asarray(img.getchannel("A"))
    # Pixels past the feather ramp but outside the core: only the color match touches them.
    inner = (
        np.asarray(
            Image.fromarray((alpha == 255).astype(np.uint8) * 255).filter(ImageFilter.MinFilter(9))
        )
        > 127
    )
    band = inner & ~core_mask(cutout, 8)
    region = result[900 : 900 + 560, 500 : 500 + 400]
    lab_out = cp._rgb_to_lab(region[band])
    lab_src = cp._rgb_to_lab(src[band])
    delta = np.linalg.norm(lab_out - lab_src, axis=1)
    assert delta.max() <= 6.0 + 1.5  # cap plus 8-bit rounding
    assert delta.mean() > 0.5  # the band was actually nudged toward the scene


@pytest.mark.parametrize(
    ("light", "side"),
    [("window_left", "right"), ("window_right", "left")],
)
def test_code_shadow_follows_light(light: str, side: str) -> None:
    flat = Image.new("RGB", SIZE, (200, 200, 200))
    scene = _png(flat)
    box = (400, 900, 300, 400)
    blank = Image.new("RGBA", (300, 400), (0, 0, 0, 0))
    ImageDraw.Draw(blank).rectangle([100, 100, 200, 399], fill=(10, 20, 30, 255))
    cutout = _png(blank)
    out, record = cp.composite_back(scene, cutout, box, code_shadow=True, light_source=light)
    assert record["shadowSource"] == "code"
    result = decode(out).astype(np.int32)
    darkening = 200 - result[..., 0]
    under = darkening[900 + 360 : 900 + 440]
    left = under[:, 300 : 550 - 10].sum()
    right = under[:, 550 + 10 : 800].sum()
    assert left > 0 and right > 0
    assert (right > left) if side == "right" else (left > right)
    below_product = darkening[1300:1400] / 200  # the product ends at y = 1299
    assert 0.15 <= below_product.max() <= 0.5
    outside = np.ones(darkening.shape, bool)
    outside[1000:1300, 500:601] = False
    assert darkening[outside].max() / 200 <= 0.5
    assert np.all(darkening[:800] == 0)


def test_no_code_shadow_leaves_flat_scene_under_box() -> None:
    scene = _png(Image.new("RGB", SIZE, (200, 200, 200)))
    blank = Image.new("RGBA", (300, 400), (0, 0, 0, 0))
    ImageDraw.Draw(blank).rectangle([100, 100, 200, 399], fill=(10, 20, 30, 255))
    out, _ = cp.composite_back(scene, _png(blank), (400, 900, 300, 400))
    result = decode(out)
    assert np.all(result[900:1300, 400:490] == 200)


def test_composite_back_is_fast() -> None:
    scene, cutout = make_scene(), make_cutout(600, 840)
    box = cp.placement_box(SIZE, "center", 0.45, (600, 840))
    cp.composite_back(scene, cutout, box, code_shadow=True, light_source="hard_sun")
    start = time.perf_counter()
    cp.composite_back(scene, cutout, box, code_shadow=True, light_source="hard_sun")
    assert time.perf_counter() - start < 1.0


def test_ai_provenance_marker_keeps_pixels() -> None:
    """T083: the stored candidate carries the IPTC trainedAlgorithmicMedia XMP and the core
    product pixels are still exactly the cutout's."""
    from app.campaign.executors.common import with_ai_marker
    from app.images.provenance import DIGITAL_SOURCE_TYPE

    cutout = make_cutout()
    out, _ = cp.composite_back(make_scene(), cutout, (500, 900, 400, 560))
    marked = with_ai_marker(out)
    assert DIGITAL_SOURCE_TYPE.encode() in marked and DIGITAL_SOURCE_TYPE.encode() not in out
    assert with_ai_marker(marked) == marked
    with Image.open(io.BytesIO(marked)) as img:
        img.load()
        assert DIGITAL_SOURCE_TYPE in (img.info.get("XML:com.adobe.xmp") or "")
    assert np.array_equal(decode(marked), decode(out))
    src = np.asarray(Image.open(io.BytesIO(cutout)).convert("RGB"))
    core = core_mask(cutout, 3)
    assert np.array_equal(decode(marked)[900 : 900 + 560, 500 : 500 + 400][core], src[core])


# Real product replaces the engine's product (PROD-02, MKT-SHP-04) and tight cutout box (SLP-C09).

MAGENTA_MIN = 170


def make_label_cutout(
    w: int = 260, h: int = 360, border: int = 0, inner_alpha: int = 254, seed: int = 5
) -> bytes:
    """A pouch-like product: kraft body, magenta label band, stripes and noise, rembg-like alpha
    (interior 254, never 255) and an optional transparent border around it."""
    rng = np.random.default_rng(seed)
    rgb = np.empty((h, w, 3), np.int16)
    rgb[:] = (196, 160, 112)
    rgb[h // 5 : h // 2, 16 : w - 16] = (240, 20, 230)
    rgb[:, ::14] -= 40
    rgb += rng.integers(-12, 13, size=rgb.shape, dtype=np.int16)
    shape = Image.new("L", (w, h), 0)
    ImageDraw.Draw(shape).rounded_rectangle([0, 0, w - 1, h - 1], radius=24, fill=inner_alpha)
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    img.putalpha(shape)
    if border:
        canvas = Image.new("RGBA", (w + 2 * border, h + border * 3), (0, 0, 0, 0))
        canvas.paste(img, (border, border * 2))
        img = canvas
    return _png(img)


def smooth_scene(size: tuple[int, int] = (1080, 1350), seed: int = 11) -> Image.Image:
    rng = np.random.default_rng(seed)
    w, h = size
    yy = np.linspace(0, 1, h)[:, None]
    base = np.stack([150 + 40 * yy, 120 + 30 * yy, 90 + 20 * yy], axis=2) * np.ones((1, w, 1))
    base += rng.normal(0, 3, size=base.shape)
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")


def magenta(rgb: np.ndarray) -> np.ndarray:
    r, g, b = (rgb[..., i].astype(int) for i in range(3))
    return (r > MAGENTA_MIN) & (b > MAGENTA_MIN) & (g < 90)


def paint_copy(scene: Image.Image, cutout: bytes, box: tuple[int, int, int, int]) -> bytes:
    """The engine's own rendering of the product: same design, re-rendered (scaled, slightly
    warmer and softer) at a box of its choosing."""
    x, y, w, h = box
    cut = Image.open(io.BytesIO(cutout)).convert("RGBA").resize((w, h), Image.Resampling.BICUBIC)
    arr = np.asarray(cut).astype(np.int16)
    arr[..., 0] = np.clip(arr[..., 0] + 6, 0, 255)
    arr[..., 3] = np.where(arr[..., 3] > 127, 255, 0)
    painted = Image.fromarray(arr.astype(np.uint8), "RGBA").filter(ImageFilter.GaussianBlur(0.7))
    out = scene.copy()
    out.paste(painted, (x, y), painted)
    return _png(out)


def test_trim_cutout_drops_transparent_border_once() -> None:
    raw = make_label_cutout(border=40)
    tight, wh = cp.trim_cutout(raw)
    assert wh == (260, 360)
    assert Image.open(io.BytesIO(tight)).size == wh
    again, wh2 = cp.trim_cutout(tight)
    assert again == tight and wh2 == wh  # idempotent, bytes untouched
    assert cp.placement_box(SIZE, "center", 0.4, wh)[2:] == (round(1920 * 0.4 * 260 / 360), 768)


def test_core_equals_cutout_when_segmenter_alpha_stops_at_254() -> None:
    """rembg masks top out at 254: the core must still be the cutout's own pixels, not a
    Reinhard-shifted copy of them (the whole-product recolor that failed SLP-C09)."""
    tight, _ = cp.trim_cutout(make_label_cutout(border=30))
    scene = _png(Image.new("RGB", SIZE, (20, 200, 40)))
    out, record = cp.composite_back(scene, tight, (300, 700, 260, 360))
    result = decode(out)[700 : 700 + 360, 300 : 300 + 260]
    img = Image.open(io.BytesIO(tight))
    src = np.asarray(img.convert("RGB"))
    alpha = np.asarray(img.getchannel("A"))
    padded = Image.fromarray(np.pad((alpha >= 250).astype(np.uint8) * 255, 4))
    core = (np.asarray(padded.filter(ImageFilter.MinFilter(7))) > 127)[4:-4, 4:-4]
    assert core.sum() > 60_000
    assert np.array_equal(result[core], src[core])
    assert record["colorMatch"]["applied"] is True


def test_real_product_replaces_the_engine_product_exactly_once() -> None:
    """The engine painted its own pouch (bigger, elsewhere): the real cutout goes over it, the
    painted rest is erased, and nothing is pasted at the unused planned placement."""
    tight, wh = cp.trim_cutout(make_label_cutout(border=40))
    scene = smooth_scene()
    size = scene.size
    planned = cp.placement_box(size, "left_third", 0.3, wh)
    painted_box = (640, 380, 330, 457)  # right side, 27% larger than planned
    generated = paint_copy(scene, tight, painted_box)

    placed = cp.place_product(generated, tight, planned)
    assert placed.source == "detected" and placed.score >= cp.DETECT_MIN_SCORE
    x, y, w, h = placed.box
    px, py, pw, ph = painted_box
    assert x <= px + 3 and y <= py + 3 and x + w >= px + pw - 3 and y + h >= py + ph - 3
    assert abs(w / h - wh[0] / wh[1]) < 0.01  # real aspect kept, never stretched

    out, record = cp.composite_back(generated, tight, placed.box, erase=placed.erase)
    result = decode(out)
    assert "erasedPx" in record
    ours = np.zeros(result.shape[:2], bool)
    alpha = np.asarray(Image.open(io.BytesIO(tight)).getchannel("A").resize((w, h))) > 0
    ours[y : y + h, x : x + w] = alpha
    # Exactly one product: label pixels only inside the real cutout, none left of the painted one.
    assert magenta(result)[~ours].sum() == 0
    assert magenta(result)[ours].sum() > 0.2 * ours.sum()
    # The unused planned placement was not touched.
    qx, qy, qw, qh = planned
    original = np.asarray(Image.open(io.BytesIO(generated)).convert("RGB"))
    assert np.array_equal(result[qy : qy + qh, qx : qx + qw], original[qy : qy + qh, qx : qx + qw])


def test_planned_placement_when_the_engine_drew_no_product() -> None:
    tight, wh = cp.trim_cutout(make_label_cutout())
    scene = smooth_scene()
    planned = cp.placement_box(scene.size, "right_third", 0.35, wh)
    placed = cp.place_product(_png(scene), tight, planned)
    assert placed.source == "planned" and placed.box == planned and placed.erase is None
    assert placed.score < cp.DETECT_MIN_SCORE


def test_cover_box_follows_a_product_cut_by_the_frame_edge() -> None:
    """Not pushed back inside the frame: that would move the real product off the painted one."""
    box = cp.cover_box((900.0, 400.0, 300.0, 400.0), (300, 400), (1080, 1350))
    assert box[0] + box[2] > 1080 and box[0] >= 890
