"""T058 (US5): a Studio revision of a plan item's run links back to the item (origin revision)."""

from __future__ import annotations

from types import SimpleNamespace

from app.planner import reconcile
from tests.campaign.conftest import wait_for
from tests.planner.conftest import TENANT_A, TENANT_B, PlannerEnv


async def test_revision_links_to_item(penv: PlannerEnv):
    plan = await penv.confirm(await penv.create())
    penv.repo.plans[(TENANT_A, plan["planId"])][0]["items"][0]["startMode"] = "now"
    await penv.planner.dispatcher.tick()
    doc = penv.doc(TENANT_A, plan["planId"])
    source = doc["items"][0]["latestRunId"]
    await wait_for(lambda: penv.doc(TENANT_A, plan["planId"])["items"][0]["state"] == "ready")
    core = penv.planner.core
    link = await reconcile.resolve_revision(core, penv.ctx(), SimpleNamespace(revisionOf=source))
    assert link == {
        "planId": plan["planId"],
        "itemId": doc["items"][0]["itemId"],
        "attempt": 2,
        "origin": "revision",
        "calendarVersion": doc["calendarVersion"],
    }
    # Another tenant cannot link to it.
    assert (
        await reconcile.resolve_revision(
            core, penv.ctx(TENANT_B), SimpleNamespace(revisionOf=source)
        )
        is None
    )
    await reconcile.record_revision(core, penv.ctx(), link, "r-revisionAAAAAAAAAA")
    item = penv.doc(TENANT_A, plan["planId"])["items"][0]
    assert item["latestRunId"] == "r-revisionAAAAAAAAAA"
    assert item["state"] == "queued"
    assert item["attempts"][-1]["origin"] == "revision"
