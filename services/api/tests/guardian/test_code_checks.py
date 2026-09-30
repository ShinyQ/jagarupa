"""T031: deterministic image code checks of the Guardian on small synthetic images."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from app.guardian.checks.base import CheckContext, Fingerprint, LayoutBox, OcrWord
from app.guardian.checks.code import CODE_CHECKS, fingerprint, label_words
from app.guardian.checks.code import people as people_mod

OCR_PARAMS = {"minConfidence": 0.5, "minLength": 2, "strayRatio": 0.85, "disclaimerRatio": 0.97}
FID = {
    "phashMax": 8,
    "ssimMinComposited": 0.9,
    "ssimMinRendered": 0.8,
    "deltaEMax": 4,
    "deltaEMaxFinal": 6,
    "cosineMin": 0.85,
    "labelRatioMin": 0.9,
}


def _flat(color: tuple[int, int, int], size: int = 128) -> np.ndarray:
    return np.full((size, size, 3), color, dtype=np.uint8)


def _cx(image: np.ndarray, **kwargs) -> CheckContext:
    kwargs.setdefault("stage", "in_loop")
    kwargs.setdefault("ocr_params", OCR_PARAMS)
    return CheckContext(image=image, **kwargs)


def test_registry_has_every_code_check() -> None:
    expected = {"BRD-PAL-01", "BRD-PAL-02"}
    expected |= {f"SLP-C{n:02d}" for n in range(1, 13)}
    expected |= {f"GRD-LAY-0{n}" for n in range(1, 5)}
    assert set(CODE_CHECKS) == expected


def test_palette_share_and_forbidden_area() -> None:
    img = _flat((3, 126, 197))
    img[:, 96:] = (57, 255, 20)  # 25 percent neon green
    run = CODE_CHECKS["BRD-PAL-01"]
    ok = run(_cx(img, palette_hex=["#037EC5"]), {"deltaE": 12, "minShare": 0.2})
    assert ok.status == "pass" and ok.metrics["paletteShare"] == pytest.approx(0.75, abs=0.02)
    bad = run(_cx(img, palette_hex=["#FF00FF"]), {"deltaE": 12, "minShare": 0.2})
    assert bad.status == "fail"
    assert run(_cx(img), {"deltaE": 12, "minShare": 0.2}).status == "skipped"

    forbidden = [{"name": "neon", "hex": "#39FF14", "delta_e": 10, "max_area_pct": 5}]
    out = CODE_CHECKS["BRD-PAL-02"](_cx(img, forbidden=forbidden), {"defaultDeltaE": 20})
    assert out.status == "fail" and out.params["color"] == "neon"
    assert out.params["areaPct"] == pytest.approx(25.0, abs=1.0)
    assert out.region is not None and out.region[0] == pytest.approx(0.75, abs=0.02)
    calm = CODE_CHECKS["BRD-PAL-02"](_cx(_flat((3, 126, 197)), forbidden=forbidden), {})
    assert calm.status == "pass"


def test_clipping_pass_and_fail() -> None:
    run = CODE_CHECKS["SLP-C02"]
    assert run(_cx(_flat((150, 140, 130))), {"maxClipShare": 0.06}).status == "pass"
    out = run(_cx(_flat((255, 0, 40))), {"maxClipShare": 0.06})
    assert out.status == "fail" and out.params["clipPct"] == 100.0


def _texture(seed: int, size: int = 96) -> np.ndarray:
    rng = np.random.default_rng(seed)
    blocks = rng.integers(40, 220, (8, 8, 3), dtype=np.uint8)
    tex = np.kron(blocks, np.ones((size // 8, size // 8, 1), dtype=np.uint8))
    yy, xx = np.mgrid[0:size, 0:size]
    tex[..., 0] = np.clip(tex[..., 0].astype(int) + (xx // 3), 0, 255).astype(np.uint8)
    return tex


def _composite(product: np.ndarray) -> tuple[np.ndarray, tuple[float, float, float, float]]:
    scene = _flat((120, 125, 118), 384)
    scene[96:192, 96:192] = product
    return scene, (0.25, 0.25, 0.25, 0.25)


def test_fidelity_identical_recolored_warped() -> None:
    tex = _texture(1)
    cutout = np.dstack([tex, np.full(tex.shape[:2], 255, np.uint8)])
    run = CODE_CHECKS["SLP-C09"]

    scene, box = _composite(tex)
    same = run(_cx(scene, product_box=box, cutout=cutout), FID)
    assert same.status == "pass", same.metrics
    assert same.params["embedding"] == "missing"
    assert same.crops["orig"].shape == same.crops["cand"].shape

    recolored = np.clip(tex.astype(int) + np.array([40, -30, -30]), 0, 255).astype(np.uint8)
    scene, box = _composite(recolored)
    out = run(_cx(scene, product_box=box, cutout=cutout), FID)
    assert out.status == "fail" and out.metrics["deltaE"] > 4

    scene, box = _composite(np.ascontiguousarray(np.rot90(tex)))
    out = run(_cx(scene, product_box=box, cutout=cutout), FID)
    assert out.status == "fail"
    assert out.metrics["ssim"] < 0.9 or out.metrics["phash"] > 8

    assert run(_cx(scene, product_box=box), FID).status == "unavailable"


def test_text_zone_clutter() -> None:
    run = CODE_CHECKS["SLP-C11"]
    params = {"edgeMax": 0.04, "lumStdMax": 18}
    flat = _flat((200, 200, 200), 256)
    assert run(_cx(flat, negative_space_zone="top_30"), params).status == "pass"
    noisy = flat.copy()
    rng = np.random.default_rng(3)
    noisy[:70] = rng.integers(0, 255, (70, 256, 3), dtype=np.uint8)
    out = run(_cx(noisy, negative_space_zone="top_30"), params)
    assert out.status == "fail" and out.region == (0.0, 0.0, 1.0, 0.3)
    assert run(_cx(noisy), params).status == "skipped"


def test_in_loop_ocr_excludes_product_label() -> None:
    words = [
        OcrWord("KOPI", 0.95, (0.42, 0.42, 0.1, 0.04)),  # label inside product box
        OcrWord("SUSU", 0.9, (0.42, 0.48, 0.1, 0.04)),
        OcrWord("x", 0.99, (0.05, 0.05, 0.02, 0.02)),  # too short
        OcrWord("blur", 0.2, (0.05, 0.1, 0.05, 0.02)),  # low confidence
    ]
    cx = _cx(_flat((128, 128, 128)), ocr=words, product_box=(0.4, 0.4, 0.2, 0.2))
    out = CODE_CHECKS["SLP-C07"](cx, {"maxWords": 0})
    assert out.status == "pass" and out.params["words"] == 0
    assert [w.text for w in label_words(cx)] == ["KOPI", "SUSU"]

    cx.ocr = [*words, OcrWord("SALE", 0.9, (0.7, 0.8, 0.1, 0.04))]
    out = CODE_CHECKS["SLP-C07"](cx, {"maxWords": 0})
    assert out.status == "fail" and out.params["words"] == 1
    assert out.region == (0.7, 0.8, 0.1, 0.04)

    cx.ocr = None
    assert CODE_CHECKS["SLP-C07"](cx, {"maxWords": 0}).status == "unavailable"


def _line(text: str, y: float) -> list[OcrWord]:
    out, x = [], 0.1
    for token in text.split():
        out.append(OcrWord(token, 0.95, (x, y, 0.05 * len(token) / 4, 0.03)))
        x += 0.06 * len(token) / 4 + 0.01
    return out


def test_composed_ocr_stray_token_and_missing_disclaimer() -> None:
    approved = [
        {"role": "headline", "text": "Kopi Susu Gula Aren"},
        {"role": "price", "text": "Rp 25.000"},
    ]
    disclaimers = [{"ruleId": "REG-FOOD-01", "text": "Simpan di tempat sejuk dan kering"}]
    layout = [LayoutBox("footer", (0.05, 0.9, 0.9, 0.06), "x", 18, 7.0)]
    base = dict(
        stage="final",
        approved_copy=approved,
        required_disclaimers=disclaimers,
        layout=layout,
        product_box=(0.3, 0.3, 0.4, 0.3),
    )
    words = _line("Kopi Susu Gula Aren", 0.05) + _line("Rp 25.000", 0.15)
    words += _line("Simpan di tempat sejuk dan kering", 0.92)
    ok = CODE_CHECKS["SLP-C07"](_cx(_flat((90, 90, 90)), ocr=words, **base), {"maxWords": 0})
    assert ok.status == "pass" and ok.extra == []

    stray = [*words[:-6], *_line("Glorbnak Xyqzt", 0.75)]
    out = CODE_CHECKS["SLP-C07"](_cx(_flat((90, 90, 90)), ocr=stray, **base), {"maxWords": 0})
    assert out.status == "fail"
    assert out.fix == "post" and out.target_agent == "composer"
    assert len(out.extra) == 1
    finding = out.extra[0]
    assert finding["ruleId"] == "REG-FOOD-01" and finding["severity"] == "BLOCKER"
    assert finding["targetAgent"] == "composer" and finding["region"] == (0.05, 0.9, 0.9, 0.06)


def test_layout_checks() -> None:
    layout = [
        LayoutBox("disclaimer", (0.05, 0.9, 0.9, 0.05), "x", 12.0, 5.0),
        LayoutBox("headline", (0.05, 0.05, 0.9, 0.1), "x", 40.0, 3.2),
    ]
    words = _line("Diskon 20% jadi Rp 25.000", 0.2)
    cx = _cx(_flat((90, 90, 90)), stage="final", layout=layout, ocr=words, brief_numbers=[20])
    cx.logo_box = (0.01, 0.4, 0.1, 0.05)
    assert CODE_CHECKS["GRD-LAY-01"](cx, {"minFontPx": 16}).params == {
        "fontPx": 12.0,
        "minPx": 16.0,
    }
    assert CODE_CHECKS["GRD-LAY-02"](cx, {"minContrast": 4.5}).status == "fail"
    assert CODE_CHECKS["GRD-LAY-03"](cx, {"safeMargin": 0.03}).status == "fail"
    assert CODE_CHECKS["GRD-LAY-04"](cx, {"maxMismatches": 0}).status == "fail"
    cx.brief_numbers = [20, 25000]
    assert CODE_CHECKS["GRD-LAY-04"](cx, {"maxMismatches": 0}).status == "pass"
    cx.layout = []
    assert CODE_CHECKS["GRD-LAY-01"](cx, {"minFontPx": 16}).status == "skipped"


def test_sameness_and_fingerprint() -> None:
    img = np.dstack([_texture(5, 128)[..., 0]] * 3)
    cx = _cx(img)
    assert CODE_CHECKS["SLP-C08"](cx, {"cosineMax": 0.92, "phashMin": 10}).status == "skipped"
    fp = fingerprint(cx)
    cx.history = [Fingerprint(fp["phash"], None, tuple(fp["centroid"]), fp["centered"])]
    out = CODE_CHECKS["SLP-C08"](cx, {"cosineMax": 0.92, "phashMin": 10})
    assert out.status == "fail" and out.metrics["minHamming"] == 0.0


def test_people_missing_model_returns_empty(monkeypatch) -> None:
    missing = Path(__file__).parent / "no-such-model.onnx"
    monkeypatch.setattr(people_mod, "FACE_MODEL", missing)
    monkeypatch.setattr(people_mod, "PALM_MODEL", missing)
    monkeypatch.setattr(people_mod, "_face", None)
    monkeypatch.setattr(people_mod, "_palm", None)
    monkeypatch.setattr(people_mod, "_face_failed", False)
    monkeypatch.setattr(people_mod, "_palm_failed", False)
    cx = _cx(_flat((128, 128, 128)))
    assert people_mod.detect_people(cx) == ([], [])
    assert people_mod.people_crops(cx) == []
    assert CODE_CHECKS["SLP-C04"](cx, {"minLapVar": 40}).status == "skipped"
