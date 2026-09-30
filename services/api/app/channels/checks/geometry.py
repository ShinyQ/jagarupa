"""CH-001 exact size, CH-002 minimum width and upscale, CH-027 Instagram API publishability."""

from __future__ import annotations

from app.channels.checks._base import Env, Outcome, failed, fmt, not_applicable, passed


def ch001(env: Env) -> Outcome:
    s, p = env.subject, env.pack
    expected, actual = f"{p.width}x{p.height}", f"{s.width}x{s.height}"
    return passed(expected, actual) if (s.width, s.height) == p.size else failed(expected, actual)


def ch002(env: Env) -> Outcome:
    s, p = env.subject, env.pack
    max_up = float(env.params["maxUpscale"])
    if p.minWidth and s.width < p.minWidth:
        return failed(f"width >= {p.minWidth}", f"width {s.width}", kind="min_width")
    if s.source_upscale is not None and s.source_upscale > max_up + 1e-6:
        return failed(
            f"upscale <= {fmt(max_up)}x", f"upscale {fmt(s.source_upscale)}x", kind="upscale"
        )
    actual = f"width {s.width}"
    if s.source_upscale is not None:
        actual += f", upscale {fmt(s.source_upscale)}x"
    return passed(f"width >= {p.minWidth or 0}, upscale <= {fmt(max_up)}x", actual)


def ch027(env: Env) -> Outcome:
    s, p = env.subject, env.pack
    if not p.apiPublishable:
        return not_applicable()  # manual upload file: the Graph API limits do not apply
    lo, hi = float(env.params["minRatio"]), float(env.params["maxRatio"])
    wmin, wmax = int(env.params["minWidth"]), int(env.params["maxWidth"])
    ratio = s.width / s.height if s.height else 0.0
    fmt_ok = sniffed_format(s.data, s.format) == "jpg"
    expected = f"ratio {fmt(lo)}..{fmt(hi)}, width {wmin}..{wmax}, jpg"
    actual = f"ratio {ratio:.3f}, width {s.width}, {sniffed_format(s.data, s.format)}"
    if lo - 1e-3 <= ratio <= hi + 1e-3 and wmin <= s.width <= wmax and fmt_ok:
        return passed(expected, actual)
    return failed(expected, actual)


def sniffed_format(data: bytes | None, declared: str) -> str:
    """Container format from magic bytes, else the declared extension (normalized)."""
    if data:
        if data[:3] == b"\xff\xd8\xff":
            return "jpg"
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return "png"
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "webp"
        if data[:6] in (b"GIF87a", b"GIF89a"):
            return "gif"
        if data[:2] == b"BM":
            return "bmp"
        if data[:4] in (b"II*\x00", b"MM\x00*"):
            return "tiff"
        return "unknown"
    return normalize_ext(declared)


def normalize_ext(ext: str) -> str:
    ext = (ext or "").lower().lstrip(".")
    return {"jpeg": "jpg", "tif": "tiff"}.get(ext, ext)


EVALUATORS = {"CH-001": ch001, "CH-002": ch002, "CH-027": ch027}
