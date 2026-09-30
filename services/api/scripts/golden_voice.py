"""Golden voice report on `dev` (015 T055, FR-052, SC-003 to SC-006). Operator tool, manual only:
needs `az login`, services/api/.env from azd and the clips in tests/golden_voice/<id>.webm. Runs
each clip through the real voice pipeline for the demo tenant and prints flag, refusal, field
and phrase-list rates. Usage: `uv run python -m scripts.golden_voice`."""

from __future__ import annotations

import asyncio
import json
import sys
import uuid
from pathlib import Path

GOLDEN = Path(__file__).resolve().parents[1] / "tests" / "golden_voice"


async def main() -> int:
    from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID, get_settings
    from app.services import Services
    from app.tenancy.context import TenantContext

    expected = json.loads((GOLDEN / "expected.json").read_text(encoding="utf-8"))
    services = Services.from_cosmos(get_settings())
    voice = services.voice
    if voice is None or not voice.enabled:
        print("voice brief is not configured on this environment")
        return 1
    tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
    membership = await services.tenants.system_get_membership(DEMO_TENANT_ID, DEMO_USER_ID)
    ctx = TenantContext.for_member(tenant, DEMO_USER_ID, list(membership.roles), True, "golden")
    await voice.consent.accept(ctx, voice.config.consent_version, "id")
    totals = {"flag": [0, 0], "refuse": [0, 0], "fields": [0, 0], "phrases": [0, 0]}
    try:
        for clip in expected["clips"]:
            path = GOLDEN / f"{clip['id']}.webm"
            if not path.exists():
                print(f"skip {clip['id']}: no clip")
                continue
            created = await voice.create(
                ctx,
                path.read_bytes(),
                "audio/webm",
                locale=clip["locale"],
                client_request_id=str(uuid.uuid4()),
                sample=True,
            )
            view = created.view
            text = view["transcript"]["text"].lower()
            quotes = [f["evidence"]["quote"].lower() for f in view["screening"]["findings"]]
            for term in clip["mustFlag"]:
                totals["flag"][1] += 1
                totals["flag"][0] += any(term.lower() in q for q in quotes)
            totals["refuse"][1] += clip["refuse"]
            totals["refuse"][0] += clip["refuse"] and view["status"] == "blocked"
            for phrase in clip["phrases"]:
                totals["phrases"][1] += 1
                totals["phrases"][0] += phrase.lower() in text
            if view["status"] == "screened" and clip["fields"]:
                mapped = await voice.map(ctx, view["voiceBriefId"], {})
                brief = mapped["mapping"]["proposedBrief"]
                flat = {**brief, **(brief.get("promo") or {})}
                for key, value in clip["fields"].items():
                    totals["fields"][1] += 1
                    totals["fields"][0] += flat.get(key) == value
            await voice.discard(ctx, view["voiceBriefId"])
            print(f"ok {clip['id']}: {view['status']}")
    finally:
        await services.close()
    for key, (hit, total) in totals.items():
        rate = f"{hit / total:.0%}" if total else "n/a"
        print(f"{key}: {hit}/{total} ({rate})")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
