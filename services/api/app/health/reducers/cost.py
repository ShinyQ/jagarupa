"""Cost reducer (T029, T061, research R6, FR-024 to FR-026).

Actual cost of a run = sum of its usage ledger entries (`costUsd` or `usd`). IDR per entry uses
the `fxIdrPerUsd` of the entry's `priceTableVersion` (current table when unknown or missing, for
example text usage). Runs that ended `succeeded` or `blocked` with an image plan but no
`image_usage` entry are incomplete: excluded from averages and counted. The estimate comparison
uses the admission estimate (`run.image.estimate.usd` plus `run.campaign.estimate.usd`), excluding
runs without one.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.health.models import Cost, CostEstimate
from app.health.reducers.percentiles import mean, rounded
from app.health.reducers.scope import TERMINAL, is_campaign


@dataclass(frozen=True)
class FxTable:
    """IDR per USD by price table version (005 versions its tables)."""

    current_version: str
    current_fx: float
    versions: dict[str, float] = field(default_factory=dict)

    def fx(self, version: str | None) -> float:
        if version and version in self.versions:
            return self.versions[version]
        return self.current_fx

    @classmethod
    def from_pricing(cls, pricing: Any) -> FxTable:
        table = pricing.table
        return cls(
            table.price_table_version,
            float(table.fx_idr_per_usd),
            {table.price_table_version: float(table.fx_idr_per_usd)},
        )


@dataclass
class RunCost:
    usd: float = 0.0
    idr: float = 0.0
    image_entries: int = 0
    fx: set[float] = field(default_factory=set)


def entry_usd(entry: dict[str, Any]) -> float:
    value = entry.get("costUsd")
    if value is None:
        value = entry.get("usd")
    try:
        return float(value or 0.0)
    except (TypeError, ValueError):
        return 0.0


def run_costs(usage: list[dict[str, Any]], fx: FxTable) -> dict[str, RunCost]:
    out: dict[str, RunCost] = {}
    for entry in usage:
        run_id = entry.get("runId")
        if not run_id:
            continue
        rc = out.setdefault(str(run_id), RunCost())
        usd = entry_usd(entry)
        rate = fx.fx(entry.get("priceTableVersion"))
        rc.usd += usd
        rc.idr += usd * rate
        rc.fx.add(rate)
        if entry.get("type") == "image_usage":
            rc.image_entries += 1
    return out


def estimate_usd(run: dict[str, Any]) -> float | None:
    total = 0.0
    found = False
    for block in ("image", "campaign"):
        value = run.get(block) or {}
        est = value.get("estimate") if isinstance(value, dict) else None
        if isinstance(est, dict) and est.get("usd") is not None:
            total += float(est["usd"])
            found = True
    return total if found and total > 0 else None


def is_incomplete(run: dict[str, Any], rc: RunCost | None) -> bool:
    return (
        run.get("state") in ("succeeded", "blocked")
        and bool(run.get("image"))
        and (rc is None or rc.image_entries == 0)
    )


def cost_runs(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [r for r in runs if is_campaign(r) and r.get("state") in TERMINAL]


def averaged(runs: list[dict[str, Any]], costs: dict[str, RunCost]) -> list[dict[str, Any]]:
    """Runs that enter cost averages: terminal campaign runs with at least one usage entry and a
    complete ledger (runs that never spent anything, such as early cancels, are not averaged)."""
    return [
        r
        for r in cost_runs(runs)
        if str(r["id"]) in costs and not is_incomplete(r, costs.get(str(r["id"])))
    ]


def cost(
    runs: list[dict[str, Any]],
    usage: list[dict[str, Any]],
    assets_made: int,
    fx: FxTable,
    overrun_pct: float,
) -> Cost:
    scoped = cost_runs(runs)
    costs = run_costs(usage, fx)
    complete = averaged(runs, costs)
    incomplete = sum(1 for r in scoped if is_incomplete(r, costs.get(str(r["id"]))))
    per_run = [costs.get(str(r["id"]), RunCost()) for r in complete]
    total_usd = sum(costs[str(r["id"])].usd for r in scoped if str(r["id"]) in costs)
    total_idr = sum(costs[str(r["id"])].idr for r in scoped if str(r["id"]) in costs)
    rates = {rate for r in scoped for rate in costs.get(str(r["id"]), RunCost()).fx}
    diffs: list[float] = []
    excluded = 0
    for run in complete:
        est = estimate_usd(run)
        if est is None:
            excluded += 1
            continue
        actual = costs.get(str(run["id"]), RunCost()).usd
        diffs.append((actual - est) / est * 100)
    excluded += incomplete
    overrun = sum(1 for d in diffs if d > overrun_pct)
    return Cost(
        runs=len(scoped),
        perRunUsd=rounded(mean(rc.usd for rc in per_run), 6),
        perRunIdr=rounded(mean(rc.idr for rc in per_run), 0),
        perAssetUsd=rounded(total_usd / assets_made, 6) if assets_made else None,
        perAssetIdr=rounded(total_idr / assets_made, 0) if assets_made else None,
        totalUsd=round(total_usd, 6),
        totalIdr=round(total_idr, 0),
        fxMin=min(rates) if rates else None,
        fxMax=max(rates) if rates else None,
        incompleteRuns=incomplete,
        estimate=CostEstimate(
            comparedRuns=len(diffs),
            excludedRuns=excluded,
            meanDiffPct=rounded(mean(diffs), 2),
            overrunShare=round(overrun / len(diffs), 4) if diffs else None,
        ),
    )
