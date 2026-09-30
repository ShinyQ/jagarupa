"""Preset weight math (T064 math part, FR-051, research R14)."""

from __future__ import annotations

import pytest

from app.campaign.config import chip_effects, reason_chips
from app.campaign.weights import apply_chips, initial_weights

PRESETS = ["pagi_di_warung", "meja_makan_hangat", "etalase_bersih"]
DEFAULT = "pagi_di_warung"


def test_initial_weights_boost_default() -> None:
    w = initial_weights(PRESETS, DEFAULT)
    assert sum(w.values()) == pytest.approx(1.0, abs=1e-5)
    assert w[DEFAULT] == pytest.approx(1.5 / 3.5, abs=1e-5)
    assert w["meja_makan_hangat"] == pytest.approx(1 / 3.5, abs=1e-5)


def test_chip_catalog() -> None:
    data = reason_chips()
    ids = [c["id"] for c in data["chips"]]
    assert ids == [
        "ini_bagus",
        "terlalu_ai",
        "warna_norak",
        "produknya_beda",
        "kurang_lokal",
        "terlalu_ramai",
        "teks_tidak_natural",
    ]
    assert all(c["labelKey"] == f"chips.{c['id']}" for c in data["chips"])
    assert data["floor"] == 0.10 and data["defaultBoost"] == 1.5
    effects = chip_effects()
    assert effects["ini_bagus"] == 1.15 and effects["terlalu_ai"] == 0.9
    assert effects["produknya_beda"] == 1.0 and effects["teks_tidak_natural"] == 1.0


def test_apply_chips_moves_weights() -> None:
    effects = chip_effects()
    w = initial_weights(PRESETS, DEFAULT)
    up = apply_chips(w, [("etalase_bersih", "ini_bagus")], DEFAULT, 0.10, effects)
    assert up["etalase_bersih"] > w["etalase_bersih"]
    assert sum(up.values()) == pytest.approx(1.0, abs=1e-5)
    down = apply_chips(w, [("etalase_bersih", "terlalu_ai")], DEFAULT, 0.10, effects)
    assert down["etalase_bersih"] < w["etalase_bersih"]
    neutral = apply_chips(w, [("etalase_bersih", "produknya_beda")], DEFAULT, 0.10, effects)
    assert neutral == pytest.approx(w, abs=1e-6)


def test_floor_holds_under_repeated_negative_chips() -> None:
    effects = chip_effects()
    w = initial_weights(PRESETS, DEFAULT)
    for _ in range(200):
        w = apply_chips(w, [("meja_makan_hangat", "warna_norak")], DEFAULT, 0.10, effects)
    assert w["meja_makan_hangat"] == pytest.approx(0.10, abs=1e-5)
    assert min(w.values()) >= 0.10 - 1e-6
    assert sum(w.values()) == pytest.approx(1.0, abs=1e-5)
    for _ in range(200):
        w = apply_chips(w, [(DEFAULT, "terlalu_ramai")], DEFAULT, 0.10, effects)
    assert DEFAULT in w and w[DEFAULT] >= 0.10 - 1e-6


def test_unknown_preset_and_chip_ignored_default_kept() -> None:
    w = {"meja_makan_hangat": 0.5, "etalase_bersih": 0.5}
    out = apply_chips(w, [("gone", "ini_bagus"), ("etalase_bersih", "unknown")], DEFAULT, 0.10, {})
    assert DEFAULT in out and out[DEFAULT] >= 0.10 - 1e-6
    assert sum(out.values()) == pytest.approx(1.0, abs=1e-5)


def test_floor_capped_when_many_presets() -> None:
    presets = [f"preset_{i:02d}" for i in range(12)]
    w = initial_weights(presets, presets[0])
    assert sum(w.values()) == pytest.approx(1.0, abs=1e-5)
    assert min(w.values()) > 0
