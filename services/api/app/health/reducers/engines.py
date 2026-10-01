"""Engine breakdown reducer (T061, research R8, FR-029).

Images attribute to `image_generation.engineId` (the serving engine); runs to their final
`run.image.servedEngine`. Fallbacks count engine switches away from an engine
(`run.image.switches[].from`); throttled counts generations with `attempts > 1`; safety discards
count generations with `safety.action == discarded`. Preview flags come from `image_engines.yaml`.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.health.models import EngineRow
from app.health.reducers.cost import FxTable, RunCost, averaged, entry_usd
from app.health.reducers.percentiles import int_or_none, mean, nearest_rank, rate, rounded
from app.health.reducers.quality import RunQuality
from app.health.reducers.scope import is_campaign, served_engine

IMAGE_DONE = frozenset({"succeeded", "discarded"})


def engine_rows(
    runs: list[dict[str, Any]],
    generations: list[dict[str, Any]],
    usage: list[dict[str, Any]],
    per_run: dict[str, RunQuality],
    costs: dict[str, RunCost],
    fx: FxTable,
    is_preview: Callable[[str], bool],
) -> list[EngineRow]:
    engines: set[str] = set()
    runs_by: dict[str, list[dict[str, Any]]] = {}
    fallbacks: dict[str, int] = {}
    for run in runs:
        if not is_campaign(run):
            continue
        engine = served_engine(run)
        if engine:
            engines.add(engine)
            runs_by.setdefault(engine, []).append(run)
        for switch in (run.get("image") or {}).get("switches") or []:
            source = switch.get("from") if isinstance(switch, dict) else None
            if source:
                engines.add(source)
                fallbacks[source] = fallbacks.get(source, 0) + 1
    gens_by: dict[str, list[dict[str, Any]]] = {}
    for gen in generations:
        if gen.get("engineId"):
            engines.add(str(gen["engineId"]))
            gens_by.setdefault(str(gen["engineId"]), []).append(gen)
    image_usd: dict[str, float] = {}
    image_idr: dict[str, float] = {}
    for entry in usage:
        if entry.get("type") == "image_usage" and entry.get("engineId"):
            engine = str(entry["engineId"])
            usd = entry_usd(entry)
            image_usd[engine] = image_usd.get(engine, 0.0) + usd
            image_idr[engine] = image_idr.get(engine, 0.0) + usd * fx.fx(
                entry.get("priceTableVersion")
            )
    rows = []
    for engine in sorted(engines):
        eng_runs = runs_by.get(engine, [])
        quality = [per_run[str(r["id"])] for r in eng_runs if str(r["id"]) in per_run]
        fp = [q.first_pass for q in quality if q.first_pass is not None]
        fin = [q.final for q in quality if q.final is not None]
        gens = gens_by.get(engine, [])
        images = [g for g in gens if g.get("status") in IMAGE_DONE]
        render = [float(g["renderMs"]) for g in gens if (g.get("renderMs") or 0) > 0]
        complete = [costs[str(r["id"])] for r in averaged(eng_runs, costs)]
        rows.append(
            EngineRow(
                engineId=engine,
                preview=is_preview(engine),
                runs=len(eng_runs),
                images=len(images),
                firstPass=rate(sum(fp), len(fp)),
                final=rate(sum(fin), len(fin)),
                slopMean=mean(s for q in quality for s in q.slop),
                renderP50Ms=int_or_none(nearest_rank(render, 50)),
                renderP95Ms=int_or_none(nearest_rank(render, 95)),
                costPerImageUsd=rounded(image_usd.get(engine, 0.0) / len(images), 6)
                if images
                else None,
                costPerImageIdr=rounded(image_idr.get(engine, 0.0) / len(images), 0)
                if images
                else None,
                costPerRunUsd=rounded(mean(c.usd for c in complete), 6),
                costPerRunIdr=rounded(mean(c.idr for c in complete), 0),
                fallbacks=fallbacks.get(engine, 0),
                throttled=sum(1 for g in gens if int(g.get("attempts") or 1) > 1),
                safetyDiscards=sum(
                    1 for g in gens if (g.get("safety") or {}).get("action") == "discarded"
                ),
            )
        )
    return rows
