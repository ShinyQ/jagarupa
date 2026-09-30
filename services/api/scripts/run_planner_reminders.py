"""Operator script (dev only, feature 014, T060): run the planner reminder job once for every
tenant with planner settings or an active plan. Deterministic notification ids make reruns safe.
The api runs the same job from its dispatcher loop; this script is for manual checks on `dev`.

Usage: `uv run python -m scripts.run_planner_reminders [--force]`
"""

from __future__ import annotations

import asyncio
import sys

from app.core.config import get_settings
from app.services import Services


async def main(force: bool) -> int:
    settings = get_settings()
    if settings.is_production:
        print("refused: dev only")
        return 1
    services = Services.from_cosmos(settings)
    try:
        if services.planner is None:
            print("skip: planner not configured")
            return 0
        sent = await services.planner.reminders.run(force=force)
        print(f"reminders created: {sent}")
    finally:
        await services.close()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main("--force" in sys.argv[1:])))
