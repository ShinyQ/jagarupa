"""Planner facade and wiring (feature 014).

`build_planner` is called by the composition root after the campaign engine is wired. It installs
the port defaults, subscribes the reconciler to 001 run terminal states and returns the facade the
routes use. The dispatcher task is started by the api lifespan (single replica).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from app.planner import ports, reconcile
from app.planner.calendar import get_calendar
from app.planner.config import get_planner_config
from app.planner.core import PlannerCore
from app.planner.dispatcher import PlanDispatcher
from app.planner.reminders import ReminderJob
from app.planner.repository import PlannerRepository
from app.planner.series_check import SeriesCheckService
from app.planner.service import PlanService
from app.planner.settings import PlannerSettingsService

if TYPE_CHECKING:
    from app.campaign.deps import CampaignDeps
    from app.core.config import Settings
    from app.guardrails.input_gate import InputGate
    from app.runs.models import Run
    from app.runs.service import RunService
    from app.tenancy.audit import AuditWriter
    from app.tenancy.context import TenantContext
    from app.tenancy.repository import TenantRepository


@dataclass
class Planner:
    core: PlannerCore
    plans: PlanService
    settings: PlannerSettingsService
    series: SeriesCheckService
    reminders: ReminderJob
    dispatcher: PlanDispatcher

    async def on_run_terminal(self, ctx: TenantContext, run: Run) -> None:
        await reconcile.on_run_terminal(self.core, ctx, run)

    def start(self) -> None:
        self.dispatcher.start()

    async def stop(self) -> None:
        await self.dispatcher.stop()


def build_planner(
    *,
    settings: Settings,
    repo: PlannerRepository,
    runs: RunService,
    tenants: TenantRepository,
    audit: AuditWriter,
    gate: InputGate,
    campaign: CampaignDeps | None,
    clock: Any = None,
) -> Planner:
    ports.install_defaults(campaign)
    core = PlannerCore(
        settings=settings,
        config=get_planner_config(),
        calendar=get_calendar(),
        repo=repo,
        runs=runs,
        tenants=tenants,
        audit=audit,
        gate=gate,
        campaign=campaign,
    )
    if clock is not None:
        core.clock = clock
    reminders = ReminderJob(core)
    planner = Planner(
        core=core,
        plans=PlanService(core),
        settings=PlannerSettingsService(core),
        series=SeriesCheckService(core),
        reminders=reminders,
        dispatcher=PlanDispatcher(core, reminders),
    )
    runs.register_terminal_callback(planner.on_run_terminal)
    if campaign is not None:
        from app.runs.kinds.base import get_kind

        kind = get_kind("campaign")

        async def resolver(ctx: TenantContext, brief: Any) -> dict | None:
            return await reconcile.resolve_revision(core, ctx, brief)

        async def listener(ctx: TenantContext, link: dict, run_id: str) -> None:
            await reconcile.record_revision(core, ctx, link, run_id)

        kind.revision_resolver = resolver  # type: ignore[attr-defined]
        kind.admitted_listener = listener  # type: ignore[attr-defined]
    return planner
