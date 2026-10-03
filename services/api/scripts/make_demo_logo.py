"""Typeset the fictional demo logo for `t-umkm-busari` (FR-055): "Bu Sari" in Baloo 2 on a cream
circle with a red ring and a small leaf mark, 1024x1024 PNG with a transparent corner area.
Adds it to `manifest.json` with slot `logo`. No model call: logos are never generated.

Usage: `uv run python -m scripts.make_demo_logo`
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.core.config import DEMO_TENANT_ID, SERVICE_ROOT

SEED_DIR = SERVICE_ROOT / "seed" / "library" / DEMO_TENANT_ID
LOGO_FILE = "logo.png"
SIZE = 1024
SCALE = 4  # supersampling for smooth edges
RED = (0xB3, 0x26, 0x1E, 255)
CREAM = (0xF2, 0xE3, 0xC6, 255)
GREEN = (0x3C, 0x7A, 0x3B, 255)
FONT_CANDIDATES = (
    SERVICE_ROOT / "assets" / "fonts" / "baloo-2" / "Baloo2-800.ttf",
    SERVICE_ROOT.parent.parent / "public" / "fonts" / "baloo-2" / "baloo-2-800.woff2",
    SERVICE_ROOT / "assets" / "fonts" / "inter" / "Inter-600.ttf",
)


def _font(px: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(str(path), px)
        except OSError:
            continue
    raise SystemExit("no usable font found for the logo")


def _leaf(cx: float, cy: float, length: float, width: float, angle: float) -> list[tuple]:
    """Lens-shaped leaf outline: two mirrored arcs between tip and base, rotated by `angle`."""
    points = []
    steps = 48
    for side in (1, -1):
        rng = range(steps + 1) if side == 1 else range(steps, -1, -1)
        for i in rng:
            t = i / steps
            x = (t - 0.5) * length
            y = side * math.sin(math.pi * t) * width / 2
            points.append((x, y))
    cos, sin = math.cos(angle), math.sin(angle)
    return [(cx + x * cos - y * sin, cy + x * sin + y * cos) for x, y in points]


def draw_logo() -> Image.Image:
    s = SIZE * SCALE
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    margin = 24 * SCALE
    ring = 56 * SCALE
    d.ellipse((margin, margin, s - margin, s - margin), fill=RED)
    d.ellipse((margin + ring, margin + ring, s - margin - ring, s - margin - ring), fill=CREAM)
    inner = 14 * SCALE
    gap = ring + 22 * SCALE
    d.ellipse(
        (margin + gap, margin + gap, s - margin - gap, s - margin - gap),
        outline=RED,
        width=inner // 2,
    )

    font = _font(196 * SCALE)
    text = "Bu Sari"
    left, top, right, bottom = d.textbbox((0, 0), text, font=font)
    tw, th = right - left, bottom - top
    leaf_h, leaf_gap = 150 * SCALE, 40 * SCALE
    group_top = (s - (leaf_h + leaf_gap + th)) / 2
    d.text(((s - tw) / 2 - left, group_top + leaf_h + leaf_gap - top), text, font=font, fill=RED)

    # Leaf mark above the wordmark: one leaf, a cream midrib and a short stem on the same axis.
    cx, cy = s / 2, group_top + leaf_h / 2
    angle = math.radians(-35)
    length, width = 200 * SCALE, 92 * SCALE
    d.polygon(_leaf(cx, cy, length, width, angle), fill=GREEN)
    ux, uy = math.cos(angle), math.sin(angle)
    half = length / 2
    d.line(
        (cx - ux * half * 0.8, cy - uy * half * 0.8, cx + ux * half * 0.7, cy + uy * half * 0.7),
        fill=CREAM,
        width=6 * SCALE,
    )
    d.line(
        (cx - ux * half * 0.9, cy - uy * half * 0.9, cx - ux * half * 1.3, cy - uy * half * 1.3),
        fill=GREEN,
        width=11 * SCALE,
    )
    return img.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def add_to_manifest(folder: Path = SEED_DIR) -> None:
    path = folder / "manifest.json"
    doc = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    files = [e for e in doc.get("files", []) if e.get("file") != LOGO_FILE]
    doc["files"] = [{"file": LOGO_FILE, "slot": "logo", "consent": None}, *files]
    doc.setdefault("tenantId", DEMO_TENANT_ID)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    out = SEED_DIR / LOGO_FILE
    draw_logo().save(out, format="PNG", optimize=True)
    add_to_manifest()
    print(f"logo written: {out} ({out.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
