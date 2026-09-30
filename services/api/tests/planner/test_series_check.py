"""Series check metrics (feature 014, R13): pure code metrics over small in-test images."""

from __future__ import annotations

import io
import json
from pathlib import Path

import numpy as np
from jsonschema import Draft202012Validator
from PIL import Image

from app.planner.series_metrics import image_stats, series_check

ROOT = Path(__file__).resolve().parents[4]
SCHEMA = json.loads((ROOT / "contracts/planner/series-check.v1.schema.json").read_text())
NOW = "2026-09-30T11:00:00Z"
CONFIG = {
    "target": 70,
    "minItems": 2,
    "weights": {"preset": 0.3, "palette": 0.35, "brightness": 0.2, "contrast": 0.15},
    "caps": {"paletteDeltaE": 25, "brightness": 20, "contrast": 15},
    "nearDuplicate": {"cosineMin": 0.92, "phashMax": 10},
}


def _png(tint: tuple[float, float, float], *, vertical: bool = False, scale: float = 1.0) -> bytes:
    ramp = np.linspace(0.2, 1.0, 64)
    grid = np.tile(ramp[:, None] if vertical else ramp[None, :], (1, 64) if vertical else (64, 1))
    rgb = np.clip(grid[..., None] * np.array(tint) * scale * 255, 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(rgb, "RGB").save(buf, format="PNG")
    return buf.getvalue()


def _id(n: int) -> str:
    return f"pi-item{n:06d}"


def _valid(result: dict) -> None:
    errors = list(Draft202012Validator(SCHEMA).iter_errors(result))
    assert not errors, errors


def test_identical_look_is_seragam() -> None:
    img = _png((1.0, 0.8, 0.6))
    stats = [image_stats(_id(i), img, "hangat") for i in range(3)]
    result = series_check(stats, "hangat", CONFIG, NOW)
    _valid(result)
    assert result["status"] == "seragam"
    assert result["score"] >= 95
    assert result["metrics"]["paletteSpreadDeltaE"] < 1.0
    assert result["metrics"]["presetMatch"] == 1.0


def test_different_grades_are_kurang_seragam() -> None:
    same = [image_stats(_id(i), _png((1.0, 0.8, 0.6)), "hangat") for i in range(3)]
    mixed = [
        image_stats(_id(0), _png((1.0, 0.7, 0.4)), "hangat"),
        image_stats(_id(1), _png((0.4, 0.7, 1.0), vertical=True), "sejuk"),
        image_stats(_id(2), _png((0.6, 0.6, 0.6), scale=0.3), None),
    ]
    base = series_check(same, "hangat", CONFIG, NOW)
    result = series_check(mixed, "hangat", CONFIG, NOW)
    _valid(result)
    assert result["status"] == "kurang_seragam"
    assert result["score"] < CONFIG["target"]
    for key in ("paletteSpreadDeltaE", "brightnessSpread", "contrastSpread"):
        assert result["metrics"][key] > base["metrics"][key]


def test_near_duplicate_pair_flagged() -> None:
    img = _png((1.0, 0.8, 0.6))
    stats = [
        image_stats(_id(1), img, "hangat", embedding=[1.0, 0.0, 0.0]),
        image_stats(_id(2), img, "hangat", embedding=[0.99, 0.14, 0.0]),
        image_stats(_id(3), _png((1.0, 0.8, 0.6), vertical=True), "hangat", embedding=[0, 0, 1.0]),
    ]
    result = series_check(stats, "hangat", CONFIG, NOW)
    _valid(result)
    assert result["metrics"]["embeddingAvailable"] is True
    dups = result["nearDuplicates"]
    assert [(d["itemA"], d["itemB"]) for d in dups] == [(_id(1), _id(2))]
    assert dups[0]["cosine"] >= 0.99
    assert dups[0]["phashDistance"] == 0


def test_missing_embedding_uses_phash_only() -> None:
    img = _png((1.0, 0.8, 0.6))
    stats = [
        image_stats(_id(1), img, "hangat", embedding=[1.0, 0.0]),
        image_stats(_id(2), img, "hangat"),
    ]
    result = series_check(stats, "hangat", CONFIG, NOW)
    _valid(result)
    assert result["metrics"]["embeddingAvailable"] is False
    assert result["nearDuplicates"] == [
        {"itemA": _id(1), "itemB": _id(2), "cosine": None, "phashDistance": 0}
    ]


def test_not_enough_items() -> None:
    stats = [image_stats(_id(1), _png((1.0, 0.8, 0.6)), "hangat")]
    result = series_check(stats, "hangat", CONFIG, NOW)
    _valid(result)
    assert result["status"] == "not_enough_items"
    assert result["score"] is None
    assert result["itemsIncluded"] == 1
    assert result["nearDuplicates"] == []
    assert result["metrics"]["embeddingAvailable"] is False
    assert all(v is None for k, v in result["metrics"].items() if k != "embeddingAvailable")
