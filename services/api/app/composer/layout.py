"""Layout engine (T024, FR-015, FR-019 to FR-025, research R8, R9).

Data-driven templates per layout class; slots are fractions of the effective safe area (per side
the max of the pack safe zone and the brand margin; the union of zones for one vertical file
serving several story channels). Negative space from the shot spec biases the text group. Text
never shrinks below the role minimum and is never truncated; optional elements drop in a fixed
priority when the text area budget is exceeded. Every text box is contrast-checked on the real
pixels and remediated with palette pairs, flat plates or a footer strip.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from PIL import Image, ImageDraw

from app.composer import contrast as con
from app.composer import marks, typeset

TEXT_ROLES = (
    "headline",
    "subhead",
    "price",
    "badge",
    "cta",
    "disclaimer",
    "registration",
    "ai_label",
)
LEGAL_ROLES = ("disclaimer", "registration", "ai_label")
TOP_GROUP = ("headline", "subhead", "price", "badge")
DROP_MAX_PRIORITY = 3


@dataclass
class TextItem:
    role: str
    text: str
    rule_id: str | None = None


@dataclass
class BrandStyle:
    fonts: dict[str, tuple[str, int]]
    palette: list[dict[str, str]]
    approved_pairs: list[tuple[str, str]]
    logos: dict[str, Image.Image]
    margin_pct: float = 5.0
    logo_width_pct: tuple[float, float] | None = None

    @property
    def colors(self) -> list[str]:
        return [c["hex"].upper() for c in self.palette if c.get("hex")] or ["#FFFFFF", "#1F1F1F"]

    def color(self, role: str) -> str | None:
        for c in self.palette:
            if c.get("role") == role or c.get("key") == role:
                return c["hex"].upper()
        return None


@dataclass
class LayoutResult:
    image: Image.Image
    boxes: list[dict[str, Any]] = field(default_factory=list)
    logo: dict[str, Any] | None = None
    marks: list[dict[str, Any]] = field(default_factory=list)
    skipped: list[dict[str, str]] = field(default_factory=list)
    findings: list[dict[str, Any]] = field(default_factory=list)
    overlay_log: list[str] = field(default_factory=list)
    text_area_pct: float = 0.0


def effective_zone(
    size: tuple[int, int], zones: list[dict[str, int]], margin_pct: float
) -> dict[str, int]:
    margin = round(margin_pct / 100 * min(size))
    out = {side: margin for side in ("top", "bottom", "left", "right")}
    for zone in zones:
        for side in out:
            out[side] = max(out[side], int(zone.get(side, 0)))
    return out


def _slots(template: dict[str, Any], negative_zone: str | None) -> list[dict[str, Any]]:
    slots = [dict(s) for s in template["slots"]]
    if negative_zone == "bottom_25":
        by_role = {s["role"]: s for s in slots}
        top = min((by_role[r]["box"][1] for r in TOP_GROUP if r in by_role), default=0.0)
        cta = by_role.get("cta")
        legal_top = min((by_role[r]["box"][1] for r in LEGAL_ROLES if r in by_role), default=1.0)
        group_end = max(
            (by_role[r]["box"][1] + by_role[r]["box"][3] for r in TOP_GROUP if r in by_role),
            default=top,
        )
        shift = max(0.0, legal_top - 0.02 - group_end)
        for role in TOP_GROUP:
            if role in by_role:
                box = list(by_role[role]["box"])
                box[1] = round(box[1] + shift, 4)
                by_role[role]["box"] = box
        if cta is not None:
            box = list(cta["box"])
            box[1] = top
            cta["box"] = box
    elif negative_zone == "right_third":
        for slot in slots:
            if slot["role"] in (*TOP_GROUP, "cta", "logo", "halal_mark"):
                x, y, w, h = slot["box"]
                slot["box"] = [round(1 - x - w, 4), y, w, h]
                slot["align"] = {"start": "end", "end": "start"}.get(slot["align"], "center")
    return slots


def _px_box(slot: dict[str, Any], area: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    ax0, ay0, ax1, ay1 = area
    aw, ah = ax1 - ax0, ay1 - ay0
    x, y, w, h = slot["box"]
    return (
        ax0 + round(x * aw),
        ay0 + round(y * ah),
        ax0 + round((x + w) * aw),
        ay0 + round((y + h) * ah),
    )


def _min_px(role: str, legal_min: int, headline_min: int, start: int) -> int:
    if role == "headline":
        return headline_min
    if role in LEGAL_ROLES:
        return legal_min
    if role == "price":
        return min(start, max(legal_min, round(headline_min * 0.8)))
    return min(start, max(legal_min, round(legal_min * 1.2)))


def _threshold(role: str, px: int, width: int, thresholds: dict[str, Any]) -> float:
    if role in LEGAL_ROLES:
        return float(thresholds["legal"])
    large = thresholds["largeHeadlineMinPxAt1080"] * width / 1080
    if role in ("headline", "price") and px >= large:
        return float(thresholds["largeHeadline"])
    return float(thresholds["body"])


def _norm(box: tuple[int, int, int, int], size: tuple[int, int]) -> list[float]:
    w, h = size
    x0, y0, x1, y1 = box
    return [round(x0 / w, 4), round(y0 / h, 4), round((x1 - x0) / w, 4), round((y1 - y0) / h, 4)]


def compose_overlays(
    photo: Image.Image,
    *,
    template: dict[str, Any],
    items: list[TextItem],
    style: BrandStyle,
    zone: dict[str, int],
    legal_min: int,
    headline_min: int,
    text_max_area_pct: float,
    cfg: dict[str, Any],
    halal_mark: Image.Image | None,
    negative_zone: str | None = None,
    force_footer: bool = False,
    draw_logo: bool = True,
) -> LayoutResult:
    canvas = photo.convert("RGB").copy()
    W, H = canvas.size
    area = (zone["left"], zone["top"], W - zone["right"], H - zone["bottom"])
    slots = {s["role"]: s for s in _slots(template, negative_zone)}
    result = LayoutResult(image=canvas)
    by_role: dict[str, list[TextItem]] = {}
    for item in items:
        by_role.setdefault(item.role, []).append(item)

    # 1. Fit every text slot (sizes are measured before anything is drawn).
    fitted: dict[str, tuple[dict[str, Any], TextItem, typeset.Fitted, tuple[int, ...]]] = {}
    for role in TEXT_ROLES:
        entries = by_role.get(role) or []
        slot = slots.get(role)
        if not entries:
            continue
        if slot is None:
            for _item in entries:
                result.skipped.append({"element": _element(role), "reason": "text_area_budget"})
            continue
        text = "\n".join(e.text for e in entries) if role == "disclaimer" else entries[0].text
        rule = entries[0].rule_id
        family, weight = style.fonts.get(slot["fontRole"]) or style.fonts["body"]
        box = _px_box(slot, area)
        start = round(slot["sizePctOfWidth"] / 100 * W)
        min_px = _min_px(role, legal_min, headline_min, start)
        max_lines = int(slot["maxLines"])
        fit = typeset.fit(
            text,
            family=family,
            weight=weight,
            box_w=box[2] - box[0],
            box_h=box[3] - box[1],
            start_px=start,
            min_px=min_px,
            max_lines=max_lines,
            fallback=style.fonts["legal"],
        )
        if fit.dropped_glyphs:
            result.findings.append(_finding("CMP-TXT-03", "MINOR", "none", role))
        if not fit.fits:
            if role == "headline":
                result.findings.append(_finding("CMP-TXT-01", "MAJOR", "rewrite", role))
            elif role in LEGAL_ROLES:
                room = area[3] - box[1]
                if fit.height > room or fit.width > area[2] - area[0]:
                    result.findings.append(_finding("CMP-TXT-02", "BLOCKER", "input", role, rule))
        fitted[role] = (
            slot,
            entries[0] if role != "disclaimer" else TextItem(role, text, rule),
            fit,
            box,
        )

    # 2. Text area budget: drop optional elements by priority (subhead, CTA, badge).
    def area_pct() -> float:
        total = sum(f[2].width * f[2].height for f in fitted.values())
        return 100 * total / (W * H)

    droppable = sorted(
        (
            (s.get("dropPriority", 99), role)
            for role, (s, _, _, _) in fitted.items()
            if s.get("optional") and s.get("dropPriority", 99) <= DROP_MAX_PRIORITY
        )
    )
    for _, role in droppable:
        if area_pct() <= text_max_area_pct:
            break
        fitted.pop(role)
        result.skipped.append({"element": _element(role), "reason": "text_area_budget"})
    result.text_area_pct = round(area_pct(), 2)

    # 3. Footer strip for legal text when requested (post fix) or when plates will not do.
    draw = ImageDraw.Draw(canvas)
    strip_color = None
    legal_roles_present = [r for r in LEGAL_ROLES if r in fitted]
    if force_footer and legal_roles_present and template.get("footerStrip"):
        spec = template["footerStrip"]
        top = min(fitted[r][3][1] for r in legal_roles_present) - round(0.01 * H)
        strip_color = style.color(spec["colorKey"]) or style.colors[0]
        draw.rectangle((0, top, W, H - zone["bottom"]), fill=con.hex_rgb(strip_color))

    # 4. Draw text with measured contrast (worst case over the dilated box on real pixels).
    thresholds = cfg["contrast"]
    pad_ratio = float((template.get("plate") or {}).get("paddingX", 1.0)) * 0.35
    for role in TEXT_ROLES:
        if role not in fitted:
            continue
        slot, item, fit, box = fitted[role]
        x = marks._align_x(slot["align"], box[0], box[2], fit.width)
        y = box[1]
        if role in LEGAL_ROLES and fit.fits:
            y = max(box[1], box[3] - fit.height)
        tbox = (x, y, x + fit.width, y + fit.height)
        need = _threshold(role, fit.px, W, thresholds)
        band = con.background_band(
            canvas, tbox, dilate=int(thresholds["dilatePx"]), percentile=thresholds["percentile"]
        )
        color, measured = con.best_text_color(style.colors, band)
        plate = None
        if measured < need:
            plate, color, measured = _plate_pair(style, need)
            pad = max(2, round(fit.px * pad_ratio))
            draw.rectangle(
                (tbox[0] - pad, tbox[1] - pad // 2, tbox[2] + pad, tbox[3] + pad // 2),
                fill=con.hex_rgb(plate),
            )
        if measured < need:
            severity = "BLOCKER" if role in LEGAL_ROLES else "MAJOR"
            result.findings.append(_finding("CMP-CON-01", severity, "post", role, item.rule_id))
        font = typeset.load_font(fit.family, fit.weight, fit.px)
        lh = typeset.line_height(font)
        for i, line in enumerate(fit.lines):
            lx = marks._align_x(slot["align"], tbox[0], tbox[2], typeset.text_width(font, line))
            draw.text((lx, tbox[1] + i * lh), line, font=font, fill=con.hex_rgb(color))
        record: dict[str, Any] = {
            "role": role,
            "box": _norm(tbox, (W, H)),
            "text": fit.text,
            "fontFamily": fit.family,
            "fontPx": fit.px,
            "contrast": round(measured, 2),
        }
        if plate:
            record["plateColor"] = plate
        elif strip_color and role in LEGAL_ROLES:
            record["plateColor"] = strip_color
        if item.rule_id:
            record["ruleId"] = item.rule_id
        result.boxes.append(record)
        result.overlay_log.append(role)

    # 5. Logo and halal mark.
    logo_slot = slots.get("logo")
    if draw_logo and logo_slot is not None:
        width_pct = style.logo_width_pct or tuple(cfg["logo"]["widthPct"])
        placed = marks.place_logo(
            canvas,
            style.logos,
            _px_box(logo_slot, area),
            logo_slot["align"],
            width_pct=width_pct,
            min_px=int(cfg["logo"]["minPx"]),
            clear_pct=float(cfg["logo"]["clearSpacePctOfHeight"]),
            busy=cfg["logo"]["busy"],
            palette=style.colors,
        )
        if placed is None:
            result.skipped.append({"element": "logo", "reason": "no_directive"})
        else:
            box = _norm(placed.box, (W, H))
            result.logo = {"box": box, "variant": placed.variant, "widthPx": placed.width_px}
            result.boxes.append({"role": "logo", "box": box})
            result.overlay_log.append("logo")
            if placed.finding:
                result.findings.append(_finding(placed.finding, "MAJOR", "input", "logo"))
    halal_slot = slots.get("halal_mark")
    if halal_mark is not None:
        if halal_slot is None:
            result.skipped.append({"element": "halal_mark", "reason": "text_area_budget"})
        else:
            placed = marks.place_halal(
                canvas,
                halal_mark,
                _px_box(halal_slot, area),
                halal_slot["align"],
                min_short_px=int(cfg["halal"]["minShortPx"]),
                width_pct=float(cfg["halal"]["widthPct"]),
            )
            box = _norm(placed.box, (W, H))
            result.marks.append({"type": "halal_mark", "box": box})
            result.boxes.append({"role": "halal_mark", "box": box})
            result.overlay_log.append("halal_mark")
    for record in result.boxes:
        if record["role"] == "registration":
            result.marks.append({"type": "registration_text", "box": record["box"]})
        elif record["role"] == "ai_label":
            result.marks.append({"type": "ai_label", "box": record["box"]})
    return result


def _plate_pair(style: BrandStyle, need: float) -> tuple[str, str, float]:
    """(plate, text, ratio): approved palette pair first, else the best palette pair."""
    for text, bg in style.approved_pairs:
        r = con.pair_ratio(text, bg)
        if r >= need:
            return bg.upper(), text.upper(), round(r, 2)
    colors = style.colors
    best = ("#FFFFFF", "#1F1F1F", con.pair_ratio("#FFFFFF", "#1F1F1F"))
    best_r = -1.0
    for bg in colors:
        for text in colors:
            if bg == text:
                continue
            r = con.pair_ratio(text, bg)
            if r > best_r:
                best_r, best = r, (bg, text, r)
    return best[0], best[1], round(best[2], 2)


def _element(role: str) -> str:
    return {"registration": "registration_text", "ai_label": "ai_label"}.get(role, role)


def _finding(
    rule_id: str, severity: str, fix: str, role: str, source_rule: str | None = None
) -> dict[str, Any]:
    out: dict[str, Any] = {"ruleId": rule_id, "severity": severity, "fix": fix, "role": role}
    if source_rule:
        out["sourceRuleId"] = source_rule
    return out
