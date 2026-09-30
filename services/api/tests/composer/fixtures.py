"""Deterministic Composer fixtures (T031): synthetic master, cutout, brand style, copy and marks.
No Azure; everything is generated in code so pixel hashes are reproducible."""

from __future__ import annotations

import io

import numpy as np
from PIL import Image, ImageDraw

from app.composer.layout import BrandStyle, TextItem
from app.composer.planner import Sources

RECIPE = {
    "base": "warm_natural",
    "temperatureK": 300,
    "tint": 0,
    "saturation": 0.95,
    "contrast": 1.0,
    "blackLift": 0.02,
    "grainSigma": 2.5,
    "vignettePct": 10,
    "sharpenPercent": 40,
}
PALETTE = [
    {"key": "merah_cabai", "role": "primary", "hex": "#B3261E"},
    {"key": "krem_singkong", "role": "secondary", "hex": "#F2E3C6"},
    {"key": "arang_hangat", "role": "neutral", "hex": "#2A2220"},
    {"key": "putih_beras", "role": "neutral", "hex": "#FAF6F4"},
]


def master(size: tuple[int, int] = (1088, 1920), seed: int = 7) -> Image.Image:
    rng = np.random.default_rng(seed)
    w, h = size
    y = np.linspace(0, 1, h)[:, None]
    base = np.stack([150 + 60 * y, 120 + 40 * y, 90 + 20 * y], axis=-1) * np.ones((h, w, 1))
    noise = rng.normal(0, 18, (h, w, 3))
    img = Image.fromarray((base + noise).clip(0, 255).astype(np.uint8), "RGB")
    ImageDraw.Draw(img).rectangle((w * 0.3, h * 0.45, w * 0.7, h * 0.75), fill=(200, 40, 30))
    return img


def cutout(size: tuple[int, int] = (300, 420)) -> Image.Image:
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rectangle((20, 20, size[0] - 20, size[1] - 20), fill=(200, 40, 30, 255))
    draw.rectangle((60, 80, size[0] - 60, 160), fill=(250, 220, 90, 255))
    return img


def photo_bytes(size: tuple[int, int] = (1600, 1200), seed: int = 3) -> bytes:
    rng = np.random.default_rng(seed)
    w, h = size
    img = Image.fromarray((rng.normal(110, 25, (h, w, 3))).clip(0, 255).astype(np.uint8), "RGB")
    ImageDraw.Draw(img).ellipse((w * 0.25, h * 0.2, w * 0.75, h * 0.8), fill=(210, 150, 60))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=92)
    return buf.getvalue()


def logo() -> Image.Image:
    img = Image.new("RGBA", (420, 160), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle((0, 0, 419, 159), radius=24, fill=(179, 38, 30, 255))
    return img


def halal() -> Image.Image:
    img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((8, 8, 248, 248), fill=(20, 110, 60, 255))
    return img


def style() -> BrandStyle:
    return BrandStyle(
        fonts={"headline": ("Baloo 2", 800), "body": ("Nunito", 600), "legal": ("Inter", 400)},
        palette=PALETTE,
        approved_pairs=[("#2A2220", "#FAF6F4"), ("#FAF6F4", "#B3261E")],
        logos={"primary": logo(), "onDark": logo()},
    )


def items(headline: str = "Keripik pedas, renyah sampai remah terakhir") -> list[TextItem]:
    return [
        TextItem("headline", headline),
        TextItem("price", "Rp25.000"),
        TextItem("cta", "Pesan sekarang"),
        TextItem("registration", "P-IRT No. 2133201011234"),
        TextItem("ai_label", "Dibuat dengan AI", "AI-01"),
    ]


def sources(**overrides) -> Sources:
    base = dict(
        run_id="r-01GOLDENRUN0000000000",
        candidate_id="cand-01GOLDENCAND000000",
        style=style(),
        master=master(),
        master_id="cand-01GOLDENCAND000000",
        product_box=(0.3, 0.45, 0.4, 0.3),
        raw_generation_ids=["gen-01GOLDEN000000"],
        c2pa_present=True,
        cutout=cutout(),
        cutout_id="la-01GOLDENASSET000000",
        library_asset_ids=["la-01GOLDENASSET000000"],
        real_photo=photo_bytes(),
        real_photo_asset_id="la-01GOLDENASSET000000",
        subject_box=(0.25, 0.2, 0.5, 0.6),
        items=items(),
        halal_mark=halal(),
        recipe=dict(RECIPE),
        preset_id="pagi_di_warung",
    )
    base.update(overrides)
    return Sources(**base)
