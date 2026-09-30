"""Mode A packshot (T034, FR-011, research R5): the real product cutout on the pack background.

No model call, no grade on product pixels, no text, logo, price, badge, border or AI label; only a
soft code-drawn contact shadow under the product on the background layer.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from PIL import Image, ImageDraw, ImageFilter

from app.composer.contrast import hex_rgb


@dataclass
class Packshot:
    image: Image.Image
    product_box: list[float]
    mask: Image.Image
    scale: float
    fill_pct: float
    upscale_capped: bool
    product: Image.Image | None = None


def compose(
    cutout: Image.Image,
    size: tuple[int, int],
    *,
    fill_range: tuple[float, float] | None,
    background: str,
    cfg: dict[str, Any],
    max_upscale: float,
    fill_override: float | None = None,
) -> Packshot:
    w, h = size
    rgba = cutout.convert("RGBA")
    bbox = rgba.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox() or (
        0,
        0,
        *rgba.size,
    )
    product = rgba.crop(bbox)
    bw, bh = product.size
    fill = fill_override or (
        (fill_range[0] + fill_range[1]) / 2 if fill_range else float(cfg["fillDefaultPct"])
    )
    # Fill is the long-side frame fill (CH-008): the product's larger normalized edge.
    scale = (fill / 100) / max(bw / w, bh / h)
    capped = scale > max_upscale
    scale = min(scale, max_upscale)
    nw, nh = max(1, round(bw * scale)), max(1, round(bh * scale))
    product = product.resize((nw, nh), Image.Resampling.LANCZOS)
    x = (w - nw) // 2
    y = min(h - nh, (h - nh) // 2 + round(cfg["offsetPct"] / 100 * h))
    canvas = Image.new("RGB", size, hex_rgb(background))
    shadow = Image.new("L", size, 0)
    radius = max(2, round(cfg["shadowRadiusPct"] / 100 * min(w, h)))
    draw = ImageDraw.Draw(shadow)
    base = y + nh
    draw.ellipse(
        (x + nw * 0.12, base - radius * 0.8, x + nw * 0.88, base + radius * 0.8),
        fill=round(255 * cfg["shadowOpacity"]),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius / 2))
    # The border band stays untouched background (CH-007 measures it).
    clear = round(cfg["clearBorderPct"] / 100 * min(w, h))
    keep = Image.new("L", size, 0)
    ImageDraw.Draw(keep).rectangle((clear, clear, w - clear - 1, h - clear - 1), fill=255)
    shadow = Image.composite(shadow, Image.new("L", size, 0), keep)
    canvas = Image.composite(Image.new("RGB", size, (0, 0, 0)), canvas, shadow)
    canvas.paste(product, (x, y), product)
    mask = Image.new("L", size, 0)
    mask.paste(product.getchannel("A"), (x, y))
    fill_pct = 100 * max(nw / w, nh / h)
    return Packshot(
        image=canvas,
        product_box=[round(x / w, 4), round(y / h, 4), round(nw / w, 4), round(nh / h, 4)],
        mask=mask,
        scale=round(scale, 4),
        fill_pct=round(fill_pct, 2),
        upscale_capped=capped,
        product=product,
    )
