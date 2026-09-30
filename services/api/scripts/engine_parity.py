"""Engine parity harness, spike S11 (T061, FR-059, research R14).

Runs the three S11 briefs on the demo tenant through `ImageService` for each selected engine
within an image budget, and writes `parity-report.<date>.json` validated against
`contracts/images/engine-parity-report.v1.schema.json`. Guardian, Slop and fidelity rates are
read from an optional JSON file produced by 006 (`{engineId: {guardianPassRate, ...}}`).
An operator reviews the report and copies the summary into `config/image_parity.yaml` in a PR.

Usage: `uv run python -m scripts.engine_parity --engines gpt-image-2,flux-2-pro --budget 12`
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
from datetime import UTC, datetime
from pathlib import Path

from jsonschema import Draft202012Validator

from app.core.config import DEMO_TENANT_ID, get_settings
from app.core.ids import iso, ulid
from app.images.capabilities import ImageOp, RenderTarget
from app.images.service import RenderRun
from app.runs.kinds.base import RunCancelled, RunFailed
from app.services import Services
from app.tenancy.context import TenantContext

REPO = Path(__file__).resolve().parents[3]
SCHEMA = REPO / "contracts" / "images" / "engine-parity-report.v1.schema.json"

BRIEFS = {
    "umkm-keripik-1x1": (
        RenderTarget(ratio="1:1", width=1080, height=1080),
        "Snack photography backdrop: a rustic bamboo tray on a warm wooden table, crisp daylight, "
        "empty center for a bag of cassava chips, appetizing, photorealistic.",
    ),
    "umkm-keripik-9x16": (
        RenderTarget(ratio="9:16", width=1080, height=1920, gen_width=1088, gen_height=1920),
        "Vertical story backdrop: warm kitchen shelf with woven baskets, soft morning light, "
        "empty middle area for a snack package, photorealistic.",
    ),
    "umkm-sambal-4x5": (
        RenderTarget(ratio="4:5", width=1080, height=1350),
        "Food backdrop: stone mortar, red chilies and shallots on a dark wooden board, "
        "moody side light, empty space for a sambal jar, photorealistic.",
    ),
}


async def measure(engines: list[str], budget: int, metrics: dict) -> dict:
    services = Services.from_cosmos(get_settings())
    assert services.images is not None
    images = services.images
    try:
        tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
        assert tenant is not None, "seed the demo tenant first"
        tenant.settings.image_engines_allowed = engines
        ctx = TenantContext.system_for(tenant)
        spent = 0
        out = []
        for engine in engines:
            latencies, rows, throttled = [], [], 0
            cs = {"analyzed": 0, "pass": 0, "needsReview": 0, "discarded": 0}
            completed, failure = 0, None
            for brief, (target, prompt) in BRIEFS.items():
                if spent >= budget:
                    failure = failure or "budget exhausted"
                    break
                spent += 1

                async def emit(event_type, data, _brief=brief, _engine=engine):
                    if event_type == "status.waiting_quota":
                        print(f"  {_engine} {_brief}: waiting position {data['position']}")

                run = RenderRun(
                    run_id=f"r-{ulid()}",
                    emit=emit,
                    cancelled=lambda: False,
                    image={"servedEngine": engine, "allowFallback": False, "switches": []},
                    reserved_image_credits=100,
                )
                op = ImageOp(stage="final", operation="generate", prompt=prompt, target=target)
                start = asyncio.get_running_loop().time()
                try:
                    result = await images.render(ctx, run, op)
                except (RunFailed, RunCancelled) as exc:
                    failure = f"{brief}: {getattr(exc, 'code', 'failed')}"
                    continue
                latencies.append(int((asyncio.get_running_loop().time() - start) * 1000))
                completed += 1
                doc = await images.generations.get(ctx, result.generation_id)
                throttled += max(0, doc["attempts"] - 1)
                if doc["safety"]["required"]:
                    cs["analyzed"] += 1
                    key = {"pass": "pass", "needs_review": "needsReview"}.get(
                        doc["safety"]["action"], "discarded"
                    )
                    cs[key] += 1
                rows.append(
                    {
                        "quality": doc["quality"],
                        "requested": doc["requested"],
                        "units": {
                            "outputTokens": doc["usage"]["outputTokens"],
                            "megapixels": doc["usage"]["megapixels"],
                        },
                        "usd": doc["costUsd"],
                    }
                )
            extra = metrics.get(engine, {})
            p50 = int(statistics.median(latencies)) if latencies else None
            p95 = (
                int(sorted(latencies)[max(0, round(0.95 * len(latencies)) - 1)])
                if latencies
                else None
            )
            out.append(
                {
                    "engineId": engine,
                    "runsPlanned": len(BRIEFS),
                    "runsCompleted": completed,
                    "failureReason": failure,
                    "p50Ms": p50,
                    "p95Ms": p95,
                    "throttled": throttled,
                    "contentSafety": cs,
                    "images": rows,
                    "guardianPassRate": extra.get("guardianPassRate"),
                    "slopPassRate": extra.get("slopPassRate"),
                    "fidelityPassRate": extra.get("fidelityPassRate"),
                    "status": "measured" if completed else "unmeasured",
                    "hidden": False,
                }
            )
        default = services.catalog.platform_default
        base = next((e for e in out if e["engineId"] == default), None)
        for entry in out:
            slow = entry["p50Ms"] is not None and entry["p50Ms"] > 60000
            gap = (
                base is not None
                and base["guardianPassRate"] is not None
                and entry["guardianPassRate"] is not None
                and base["guardianPassRate"] - entry["guardianPassRate"] > 20
            )
            if entry["engineId"] != default and (slow or gap):
                entry["status"], entry["hidden"] = "below_bar", True
        stamp = datetime.now(UTC).strftime("%Y%m%d")
        return {
            "v": 1,
            "reportId": f"par-{stamp}-{ulid()[-6:].lower()}",
            "measuredAt": iso(),
            "environment": "dev",
            "briefs": list(BRIEFS),
            "defaultEngine": default,
            "bar": {"maxGuardianGapPoints": 20, "maxP50Ms": 60000},
            "engines": out,
        }
    finally:
        await services.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engines", default="gpt-image-2,flux-2-pro")
    parser.add_argument("--budget", type=int, default=12, help="maximum image operations")
    parser.add_argument("--metrics", type=Path, help="optional 006 Guardian/Slop/fidelity JSON")
    parser.add_argument("--out", type=Path, default=Path("."))
    args = parser.parse_args()
    metrics = json.loads(args.metrics.read_text()) if args.metrics else {}
    engines = [e for e in args.engines.split(",") if e]
    report = asyncio.run(measure(engines, args.budget, metrics))
    errors = list(Draft202012Validator(json.loads(SCHEMA.read_text())).iter_errors(report))
    if errors:
        print("report does not validate:", [e.message for e in errors], file=sys.stderr)
        return 1
    path = args.out / f"parity-report.{report['reportId'][4:12]}.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
