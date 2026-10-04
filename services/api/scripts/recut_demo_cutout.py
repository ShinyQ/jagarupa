"""Re-cut a demo library cutout whose segmentation kept a prop next to the product.

rembg keeps every salient object, so `sambal-hero.jpg` (`t-umkm-busari`) cut the jar together
with the cobek (stone mortar) behind it, and every Sambal promo pasted that mortar fragment. This
keeps only the product: the existing cutout alpha is limited to the column under the product's
cap (the largest red region, plus a margin), each column starts at the cap's top edge, and the
largest connected piece is kept. The cutout PNG is overwritten in place (the old one is kept as
`cutout.orig.png`) and `cutout.bbox`, `foregroundRatio` and `segmenter` are updated. The Guardian
embeds the cutout at check time, so nothing else is derived from it. Demo tenant only, dry run by
default (writes a magenta preview next to `--preview`).

Usage:
  uv run python -m scripts.recut_demo_cutout --asset la-... [--preview out.png] [--confirm]
"""

from __future__ import annotations

import argparse
import asyncio
import io
import sys

import cv2
import numpy as np
from PIL import Image

from app.core.config import DEMO_TENANT_ID, get_settings
from app.services import Services
from app.tenancy.context import TenantContext

SEGMENTER = "rembg:isnet-general-use+cap-column"
MARGIN = 0.04


def cap_column_cut(rgba: np.ndarray) -> np.ndarray | None:
    """New alpha keeping only the product under its red cap, or None when no cap is found."""
    alpha = rgba[..., 3].astype(np.float32)
    hsv = cv2.cvtColor(np.ascontiguousarray(rgba[..., :3]), cv2.COLOR_RGB2HSV)
    red = (
        ((hsv[..., 0] < 8) | (hsv[..., 0] > 170))
        & (hsv[..., 1] > 120)
        & (hsv[..., 2] > 90)
        & (alpha > 128)
    ).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(red, 8)
    if n < 2:
        return None
    cap = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    x, y, w, h = (int(v) for v in stats[cap, :4])
    height, width = alpha.shape
    margin = int(MARGIN * w)
    x0, x1 = max(0, x - margin), min(width, x + w + margin)
    out = np.zeros_like(alpha)
    out[:, x0:x1] = alpha[:, x0:x1]
    cap_mask = labels == cap
    for col in range(x0, x1):
        rows = np.nonzero(cap_mask[:, col])[0]
        top = int(rows[0]) if rows.size else y + h // 3
        out[:top, col] = 0
    keep = (out > 8).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(keep, 8)
    if n < 2:
        return None
    main = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    out[labels != main] = 0
    return out.astype(np.uint8)


def _bbox(alpha: np.ndarray) -> list[float]:
    ys, xs = np.nonzero(alpha > 8)
    h, w = alpha.shape
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
    return [round(x0 / w, 4), round(y0 / h, 4), round((x1 - x0) / w, 4), round((y1 - y0) / h, 4)]


async def recut(asset_id: str, preview: str | None, confirm: bool) -> int:
    services = Services.from_cosmos(get_settings())
    try:
        tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
        if tenant is None:
            print("demo tenant not found")
            return 1
        ctx = TenantContext.system_for(tenant)
        found = await services.library_repo.get_asset(ctx, asset_id)
        if found is None or found[0].cutout.file is None:
            print(f"{asset_id}: asset or cutout not found")
            return 1
        asset, etag = found
        raw = await services.library.blobs.get(ctx, asset.cutout.file)
        rgba = np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA")).copy()
        alpha = cap_column_cut(rgba)
        if alpha is None:
            print(f"{asset_id}: no red cap found, nothing changed")
            return 1
        before, after = asset.cutout.bbox, _bbox(alpha)
        ratio = round(float((alpha > 127).mean()), 4)
        print(f"{asset_id}: bbox {before} -> {after}")
        print(f"foreground ratio {asset.cutout.foregroundRatio} -> {ratio}")
        rgba[..., 3] = alpha
        if preview:
            img = Image.fromarray(rgba)
            bg = Image.new("RGBA", img.size, (255, 0, 255, 255))
            bg.alpha_composite(img)
            bg.convert("RGB").save(preview)
            print(f"preview: {preview}")
        if not confirm:
            print("dry run: nothing written (pass --confirm)")
            return 0
        ref = asset.cutout.file
        folder = ref.blob.split("/", 1)[1].rsplit("/", 1)[0]
        await services.library.blobs.put(
            ctx, ref.container, f"{folder}/cutout.orig.png", raw, "image/png"
        )
        buf = io.BytesIO()
        Image.fromarray(rgba).save(buf, format="PNG")
        new_ref = await services.library.blobs.put(
            ctx, ref.container, f"{folder}/cutout.png", buf.getvalue(), "image/png"
        )
        update = {"file": new_ref, "bbox": after, "foregroundRatio": ratio, "segmenter": SEGMENTER}
        asset.cutout = asset.cutout.model_copy(update=update)
        await services.library_repo.replace_asset(ctx, asset, etag)
        print(f"{asset_id}: cutout replaced (old kept as cutout.orig.png)")
        return 0
    finally:
        await services.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--asset", required=True)
    parser.add_argument("--preview")
    parser.add_argument("--confirm", action="store_true", help="write (default is a dry run)")
    args = parser.parse_args()
    sys.exit(asyncio.run(recut(args.asset, args.preview, args.confirm)))


if __name__ == "__main__":
    main()
