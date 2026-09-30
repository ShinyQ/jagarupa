"""014 planner ports implemented by 010: approval state of planned runs, planner reminders as
owner notifications (created once), and `revisionOf: ap-...` resolved to the source run."""

from __future__ import annotations

from types import SimpleNamespace

from app.approval.planner_ports import (
    ApprovalStatePort,
    PlannerNotifications,
    wrap_revision_resolver,
)
from app.planner import ports as planner_ports
from tests.approval.conftest import approve
from tests.conftest import TENANT_A


async def test_ports_are_registered_and_report_state(aenv):
    assert isinstance(planner_ports.get("approvals"), ApprovalStatePort)
    assert isinstance(planner_ports.get("notifications"), PlannerNotifications)
    seeded = await aenv.seed()
    port = ApprovalStatePort(aenv.service.deps.repo)
    assert await port.state(aenv.ctx(), seeded["runId"]) == (seeded["approvalId"], "pending")
    await approve(aenv, seeded)
    assert await port.state(aenv.ctx(), seeded["runId"]) == (seeded["approvalId"], "approved")
    assert await port.state(aenv.ctx(), "r-01JNORUN0000000000") == (None, None)


async def test_planner_reminders_reach_the_owner_once(aenv):
    port = PlannerNotifications(aenv.service.deps.repo)
    system = aenv.env.ctx(TENANT_A)
    args = ("n-" + "a" * 24, "plan_items_waiting")
    kwargs = {"params": {"count": 2, "daysLeft": 3, "momentNameKey": "moments.ramadan"}}
    assert await port.create_if_absent(system, *args, plan_id="pl-01JPLAN00000000001", **kwargs)
    assert not await port.create_if_absent(system, *args, **kwargs)
    listed = await aenv.service.notifications.list(aenv.ctx())
    item = listed["items"][0]
    assert item["kind"] == "plan_items_waiting" and item["planId"] == "pl-01JPLAN00000000001"
    assert item["titleKey"] == "notifications.plan_items_waiting" and listed["unread"] == 1


async def test_revision_of_approval_maps_to_source_run(aenv):
    seeded = await aenv.seed()
    seen = []

    async def planner_resolver(ctx, brief):
        seen.append(brief.revisionOf)
        return {"planId": "pl-x"}

    kind = SimpleNamespace(revision_resolver=planner_resolver)
    wrap_revision_resolver(kind, aenv.service.deps.repo)
    link = await kind.revision_resolver(
        aenv.ctx(), SimpleNamespace(revisionOf=seeded["approvalId"])
    )
    assert link == {"planId": "pl-x"} and seen == [seeded["runId"]]
    assert (
        await kind.revision_resolver(
            aenv.ctx(), SimpleNamespace(revisionOf="ap-01JMISSING00000000")
        )
        is None
    )
