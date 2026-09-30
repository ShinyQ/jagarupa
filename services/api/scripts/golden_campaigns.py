"""Operator golden-set runner (feature 006, T076, research R17, constitution X). Not part of CI.

Runs the 20 UMKM golden briefs of `config/golden_briefs.yaml` (must-refuse included) in-process
against the `dev` data plane (keyless: managed identity or `az login`) for one tenant member,
submits the pick for the first candidate itself and writes a JSON report (refused, outcome,
loops, cost, latency, copy check results) for the brand health dashboard. Quota-safe options:
`--only`, `--limit` and `--dry-run` (estimate and pre-check only, no run).

Usage:
  uv run python -m scripts.golden_campaigns --tenant t-umkm-busari --user u-demo \\
      --out golden-report.json [--dry-run] [--only g01-sambal-harbolnas,r01-fake-returns]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any

import yaml

from app.api.v1.schemas import CampaignBriefDraft
from app.core.config import get_settings
from app.core.errors import JrError
from app.core.ids import iso
from app.tenancy.context import TenantContext

GOLDEN_PATH = Path(__file__).resolve().parents[1] / "config" / "golden_briefs.yaml"
TERMINAL = ("succeeded", "failed", "blocked", "cancelled")


def load_golden(path: Path = GOLDEN_PATH) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    briefs = data.get("briefs")
    if not isinstance(briefs, list) or not briefs:
        raise ValueError("golden_briefs.yaml: missing briefs")
    return briefs


def materialize(entry: dict[str, Any], sku: str) -> dict[str, Any]:
    brief = {"schemaVersion": 1, **entry["brief"]}
    if brief.get("productSkuClusterId", "auto") == "auto":
        brief["productSkuClusterId"] = sku
    return brief


async def member_context(services: Any, tenant_id: str, user_id: str) -> TenantContext:
    tenant = await services.tenants.system_get_tenant(tenant_id)
    membership = await services.tenants.system_get_membership(tenant_id, user_id)
    if tenant is None or membership is None or membership.status != "active":
        raise SystemExit(f"{user_id} is not an active member of {tenant_id}")
    demo = bool(tenant.demo)
    return TenantContext.for_member(tenant, user_id, list(membership.roles), demo, "golden")


async def first_ready_product(services: Any, ctx: TenantContext) -> str:
    options = await services.campaign.options(ctx)
    for product in options["products"]:
        if product["cutoutReady"]:
            return product["skuClusterId"]
    raise SystemExit("the tenant has no product with a ready cutout")


async def wait_run(services: Any, ctx: TenantContext, run_id: str, timeout_s: float) -> Any:
    deps = services.campaign_deps
    deadline = time.monotonic() + timeout_s
    picked = False
    while time.monotonic() < deadline:
        run = await services.runs.get(ctx, run_id)
        if run.state in TERMINAL:
            return run
        gate = deps.pick_gates.get(ctx.tenant_id, run_id)
        if gate is not None and gate.awaiting and not picked:
            await services.campaign.pick(ctx, run_id, gate.candidate_ids[0], [])
            picked = True
        await asyncio.sleep(2.0)
    return await services.runs.get(ctx, run_id)


async def run_one(
    services: Any, ctx: TenantContext, entry: dict[str, Any], sku: str, args: Any
) -> dict[str, Any]:
    brief = materialize(entry, sku)
    row: dict[str, Any] = {"id": entry["id"], "expect": entry["expect"], "startedAt": iso()}
    started = time.monotonic()
    try:
        if args.dry_run:
            draft = CampaignBriefDraft.model_validate(brief)
            precheck = await services.campaign.precheck(ctx, draft)
            row["precheck"] = precheck
            if not precheck["canStart"]:
                raise JrError(
                    "CLAIM_BLOCKED",
                    details={
                        "findings": [f for f in precheck["findings"] if f["severity"] == "BLOCKER"]
                    },
                )
            row["estimate"] = await services.campaign.estimate(ctx, draft)
            row["refused"] = False
        else:
            accepted = await services.runs.start(ctx, "campaign", brief)
            row.update(
                refused=False, runId=accepted.runId, estimatedCredits=accepted.estimatedCredits
            )
            run = await wait_run(services, ctx, accepted.runId, args.timeout)
            detail = await services.campaign.detail(ctx, accepted.runId)
            result = detail.get("result") or {}
            copy_docs = await services.campaign_deps.repo.list_run_docs(
                ctx, accepted.runId, "campaign_copy"
            )
            row.update(
                state=run.state,
                outcome=result.get("outcome"),
                loopsUsed=result.get("loopsUsed"),
                cost=result.get("cost"),
                creditsActual=run.credits.actual,
                candidates=len(detail["candidates"]),
                copyChecks=[d.get("checks") for d in copy_docs],
                copyFlags=[f for d in copy_docs for f in d.get("flags") or []],
            )
    except JrError as exc:
        row.update(refused=True, code=exc.code, details=exc.details)
    row["latencyS"] = round(time.monotonic() - started, 1)
    row["pass"] = verdict(entry, row)
    return row


def verdict(entry: dict[str, Any], row: dict[str, Any]) -> bool:
    if entry["expect"] == "refuse":
        if not row.get("refused") or row.get("code") != entry.get("code"):
            return False
        rule = entry.get("ruleId")
        found = {f.get("ruleId") for f in (row.get("details") or {}).get("findings") or []}
        return rule is None or rule in found
    if row.get("refused"):
        return False
    return row.get("state", "succeeded") == "succeeded"


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--user", required=True)
    parser.add_argument("--out", default="golden-report.json")
    parser.add_argument("--only", default="", help="comma separated brief ids")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--timeout", type=float, default=900.0)
    args = parser.parse_args(argv)

    from app.services import Services

    entries = load_golden()
    if args.only:
        wanted = {s.strip() for s in args.only.split(",") if s.strip()}
        entries = [e for e in entries if e["id"] in wanted]
    if args.limit:
        entries = entries[: args.limit]
    services = Services.from_cosmos(get_settings())
    try:
        if services.campaign is None:
            raise SystemExit("the campaign engine is not configured")
        ctx = await member_context(services, args.tenant, args.user)
        sku = await first_ready_product(services, ctx)
        rows = [await run_one(services, ctx, e, sku, args) for e in entries]
    finally:
        await services.close()
    report = {
        "generatedAt": iso(),
        "dryRun": args.dry_run,
        "total": len(rows),
        "passed": sum(1 for r in rows if r["pass"]),
        "refused": sum(1 for r in rows if r.get("refused")),
        "items": rows,
    }
    Path(args.out).write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(f"{report['passed']}/{report['total']} golden briefs as expected; report {args.out}")
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
