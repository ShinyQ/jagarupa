"""Guardian day-1 calibration (T065, research R14, FR-026 to FR-029).

    uv run python -m scripts.calibrate_guardian --set manifest.json --out out/ [--skip-vision]

Reads a labeled manifest (see `scripts/calibration_manifest.md`), computes every code metric on
each image (same checks as the engine), optionally runs the first pass and the final judge on the
hard-gate subset, and proposes thresholds: for each metric the Youden J best cut between the
`real` and `generated` classes (or the documented default when separation is poor). It writes
`calibration-report.json` (false pass and false fail per threshold, Cohen's kappa per hard gate,
first-pass versus final agreement per 2-point band) and `guardian_calibration.proposed.yaml`. A
human reviews the proposal and commits it as `config/guardian_calibration.yaml` with a new version.
Consented, fictional images only (no customer data).
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

import yaml

# (check id, metric) -> (threshold param, direction): `max` fails above the cut (generated is
# higher), `min` fails below the cut (generated is lower).
METRIC_PARAMS: dict[tuple[str, str], tuple[str, str]] = {
    ("SLP-C01", "colorfulness"): ("absMax", "max"),
    ("SLP-C02", "clipShare"): ("maxClipShare", "max"),
    ("SLP-C03", "tealShare"): ("maxShare", "max"),
    ("SLP-C04", "minLapVar"): ("minLapVar", "min"),
    ("SLP-C05", "lce"): ("maxLce", "max"),
    ("SLP-C05", "ring"): ("maxRing", "max"),
    ("SLP-C06", "sigma"): ("minSigma", "min"),
    ("SLP-C09", "ssim"): ("ssimMinComposited", "min"),
    ("SLP-C09", "deltaE"): ("deltaEMax", "max"),
    ("SLP-C09", "cosine"): ("cosineMin", "min"),
    ("SLP-C09", "phash"): ("phashMax", "max"),
    ("SLP-C11", "edgeDensity"): ("edgeMax", "max"),
    ("SLP-C11", "lumStd"): ("lumStdMax", "max"),
}
MIN_J = 0.3  # below this separation the documented default is kept


def youden(real: list[float], generated: list[float], direction: str) -> tuple[float, float]:
    """(best cut, J). `max`: generated flagged when value > cut; `min`: when value < cut."""
    values = sorted(set(real + generated))
    best_cut, best_j = values[0] if values else 0.0, -1.0
    for cut in values:
        if direction == "max":
            tpr = sum(v > cut for v in generated) / max(len(generated), 1)
            fpr = sum(v > cut for v in real) / max(len(real), 1)
        else:
            tpr = sum(v < cut for v in generated) / max(len(generated), 1)
            fpr = sum(v < cut for v in real) / max(len(real), 1)
        j = tpr - fpr
        if j > best_j:
            best_cut, best_j = cut, j
    return best_cut, best_j


def rates(real: list[float], generated: list[float], cut: float, direction: str) -> dict:
    flag = (lambda v: v > cut) if direction == "max" else (lambda v: v < cut)
    return {
        "falseFail": round(sum(flag(v) for v in real) / max(len(real), 1), 4),
        "falsePass": round(sum(not flag(v) for v in generated) / max(len(generated), 1), 4),
    }


def kappa(pairs: list[tuple[bool, bool]]) -> float | None:
    """Cohen's kappa between human labels and Guardian gate outcomes."""
    if not pairs:
        return None
    n = len(pairs)
    agree = sum(a == b for a, b in pairs) / n
    pa = sum(a for a, _ in pairs) / n
    pb = sum(b for _, b in pairs) / n
    expected = pa * pb + (1 - pa) * (1 - pb)
    return round((agree - expected) / (1 - expected), 4) if expected < 1 else 1.0


def bump(version: str) -> str:
    major, minor, patch = (int(p) for p in version.split("."))
    return f"{major}.{minor + 1}.0" if major == 0 else f"{major + 1}.0.0"


def propose(
    manifest: dict[str, Any], base: dict[str, Any], *, operator: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Pure proposal from per-item metrics (`items[].metrics[checkId][metric]`)."""
    items = manifest.get("items") or []
    proposed = json.loads(json.dumps(base))
    report: dict[str, Any] = {"setId": manifest.get("setId"), "thresholds": {}, "gates": {}}
    for (check_id, metric), (param, direction) in METRIC_PARAMS.items():
        real = [
            float(i["metrics"][check_id][metric])
            for i in items
            if i.get("class") == "real" and metric in (i.get("metrics") or {}).get(check_id, {})
        ]
        gen = [
            float(i["metrics"][check_id][metric])
            for i in items
            if i.get("class") == "generated"
            and metric in (i.get("metrics") or {}).get(check_id, {})
        ]
        if not real or not gen:
            continue
        cut, j = youden(real, gen, direction)
        default = (base.get("checks") or {}).get(check_id, {}).get(param)
        chosen = round(cut, 4) if j >= MIN_J else default
        if chosen is None:
            continue
        proposed.setdefault("checks", {}).setdefault(check_id, {})[param] = chosen
        report["thresholds"].setdefault(check_id, {})[param] = {
            "value": chosen,
            "youdenJ": round(j, 4),
            "keptDefault": j < MIN_J,
            **rates(real, gen, float(chosen), direction),
        }
    for gate in sorted({g for i in items for g in (i.get("gateLabels") or {})}):
        pairs = [
            (bool(i["gateLabels"][gate]), bool((i.get("gateOutcomes") or {}).get(gate)))
            for i in items
            if gate in (i.get("gateLabels") or {}) and gate in (i.get("gateOutcomes") or {})
        ]
        report["gates"][gate] = {"n": len(pairs), "kappa": kappa(pairs)}
    bands: dict[str, list[bool]] = {}
    for item in items:
        first, final = item.get("firstPassScore"), item.get("finalScore")
        if first is None or final is None:
            continue
        band = f"{int(first) // 2 * 2}-{int(first) // 2 * 2 + 1}"
        bands.setdefault(band, []).append((first >= 75) == (final >= 75))
    report["agreement"] = {b: round(sum(v) / len(v), 4) for b, v in sorted(bands.items())}
    proposed["version"] = bump(str(base.get("version", "0.1.0")))
    proposed["status"] = "calibrated"
    proposed["provenance"] = {
        "setId": str(manifest.get("setId") or "unknown")[:80],
        "date": dt.date.today().isoformat(),
        "operator": operator[:80],
        "reportRef": "calibration-report.json",
    }
    return proposed, report


def _metrics(image: bytes, item: dict[str, Any]) -> dict[str, dict[str, float]]:
    """Code metrics of one image with the engine's checks (no Azure)."""
    from app.guardian.calibration import load_calibration
    from app.guardian.checks.base import CheckContext
    from app.guardian.checks.code import CODE_CHECKS, detect_people
    from app.guardian.engine import decode

    cal = load_calibration()
    cx = CheckContext(stage="in_loop", image=decode(image), ocr=None, ocr_params=cal.ocr)
    cx.faces, cx.hands = detect_people(cx)
    out: dict[str, dict[str, float]] = {}
    for check_id in {c for c, _ in METRIC_PARAMS}:
        fn = CODE_CHECKS.get(check_id)
        if fn is None:
            continue
        res = fn(cx, cal.params(check_id, item.get("engine")))
        if res.metrics:
            out[check_id] = dict(res.metrics)
    return out


async def run(args: argparse.Namespace) -> int:
    manifest = json.loads(Path(args.set).read_text(encoding="utf-8"))
    root = Path(args.set).parent
    for item in manifest.get("items") or []:
        if "metrics" not in item and item.get("path"):
            item["metrics"] = await asyncio.to_thread(
                _metrics, (root / item["path"]).read_bytes(), item
            )
    if not args.skip_vision:
        print("vision judging runs on dev with the api settings; use --skip-vision offline")
    base = yaml.safe_load(Path(args.base).read_text(encoding="utf-8"))
    proposed, report = propose(manifest, base, operator=args.operator)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "calibration-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (out / "guardian_calibration.proposed.yaml").write_text(
        yaml.safe_dump(proposed, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    print(f"wrote {out}/calibration-report.json and guardian_calibration.proposed.yaml")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--set", required=True, help="labeled manifest JSON")
    parser.add_argument("--out", default="calibration-out")
    parser.add_argument(
        "--base", default=str(Path(__file__).parents[1] / "config" / "guardian_calibration.yaml")
    )
    parser.add_argument("--operator", default="operator")
    parser.add_argument("--skip-vision", action="store_true")
    return asyncio.run(run(parser.parse_args(argv)))


if __name__ == "__main__":
    sys.exit(main())
