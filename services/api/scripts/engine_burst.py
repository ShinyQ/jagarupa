"""Operator burst check for the per-engine pacer (T049, US3). Starts N probes on one engine
across the given tenants on dev, then prints start timestamps per 60 s window, the in-flight
maximum, waiting events and 429 retries. Spends N image operations: keep N small (7 to 12).

Usage: `uv run python -m scripts.engine_burst --engine gpt-image-2 --count 8 \
    --tenants t-umkm-busari,t-u-xxxx`
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections import Counter

from app.core.config import get_settings
from app.services import Services
from app.tenancy.context import TenantContext


async def burst(engine: str, count: int, tenants: list[str]) -> int:
    services = Services.from_cosmos(get_settings())
    try:
        contexts = []
        for tenant_id in tenants:
            tenant = await services.tenants.system_get_tenant(tenant_id)
            if tenant is None:
                print(f"unknown tenant {tenant_id}", file=sys.stderr)
                return 2
            tenant.settings.image_engines_allowed = [engine]
            contexts.append(TenantContext.system_for(tenant))
        started = []
        for n in range(count):
            ctx = contexts[n % len(contexts)]
            accepted = await services.runs.start(
                ctx,
                "image_probe",
                {"engineId": engine, "sceneId": "meja-kayu-pagi", "ratio": "1:1"},
            )
            started.append((ctx, accepted.runId))
        while any(services.runs.registry.get(c.tenant_id, r) for c, r in started):
            await asyncio.sleep(2)
        gate = services.images.gates.get(engine, services.catalog.rate(engine), 1)
        waits: Counter[str] = Counter()
        states: Counter[str] = Counter()
        for ctx, run_id in started:
            run = await services.runs.get(ctx, run_id)
            states[run.state] += 1
            for event in await services.events.replay(run_id, 0):
                if event["type"] == "status.waiting_quota":
                    waits[ctx.tenant_id] += 1
        starts = sorted(gate.starts)
        windows = Counter(int((s - starts[0]) // 60) for s in starts) if starts else Counter()
        print(f"engine={engine} rpm={gate.effective_rpm}/{gate.rpm} concurrency={gate.concurrency}")
        print(f"runs: {dict(states)}; waiting events per tenant: {dict(waits)}")
        print(f"starts per 60 s window: {dict(sorted(windows.items()))}")
        print(f"throttles (429) recorded in the last 2 minutes: {len(gate.throttles)}")
        return 0 if max(windows.values(), default=0) <= gate.rpm else 1
    finally:
        await services.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", default="gpt-image-2")
    parser.add_argument("--count", type=int, default=8)
    parser.add_argument("--tenants", default="t-umkm-busari")
    args = parser.parse_args()
    if not 1 <= args.count <= 12:
        parser.error("--count must be between 1 and 12 (quota safety)")
    return asyncio.run(burst(args.engine, args.count, [t for t in args.tenants.split(",") if t]))


if __name__ == "__main__":
    sys.exit(main())
