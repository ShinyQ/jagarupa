# Contracts: 014 Campaign Planner

Frozen before implementation (constitution XIII). Implementation copies them into the repo-level `contracts/` tree checked by CI on every pull request without Azure. Everything is flat (no `anyOf`, `oneOf`, `allOf`); responses carry no tenant ids. **No new run event types** (item progress reuses the 001/005/006 events) and **no MCP tools** are added.

| File | Repo location | CI check |
|---|---|---|
| [openapi.planner.yaml](openapi.planner.yaml) | surface of `contracts/openapi/api.snapshot.json` | 001 snapshot diff (20 operations); flat lint; `POST /api/v1/runs` request schema has no plan linkage |
| [moment-calendar.v1.schema.json](moment-calendar.v1.schema.json), [examples/moment-calendar.seed.example.json](examples/moment-calendar.seed.example.json) | `contracts/planner/` | `services/api/config/moment_calendar.yaml` validates; loader rule checks (fixed, monthly window, configured, regional provinces); unique ids; configured years unique |
| [calendar-view.v1.schema.json](calendar-view.v1.schema.json), [examples/calendar-view.quarter.example.json](examples/calendar-view.quarter.example.json) | `contracts/planner/` | example and resolver outputs validate |
| [campaign-plan.v1.schema.json](campaign-plan.v1.schema.json), [examples/campaign-plan.active.example.json](examples/campaign-plan.active.example.json) | `contracts/planner/` | example validates with the merged CampaignBrief; api responses validate; no `tenantId` property |
| [plan-estimate.v1.schema.json](plan-estimate.v1.schema.json), [examples/plan-estimate.example.json](examples/plan-estimate.example.json) | `contracts/planner/` | example validates |
| [series-check.v1.schema.json](series-check.v1.schema.json), [examples/series-check.example.json](examples/series-check.example.json) | `contracts/planner/` | example validates |
| [planner-settings.v1.schema.json](planner-settings.v1.schema.json), [custom-moment.v1.schema.json](custom-moment.v1.schema.json) | `contracts/planner/` | schema check |
| [campaign-brief.v1.patch.json](campaign-brief.v1.patch.json) | merged into `contracts/campaign/campaign-brief.v1.schema.json` (after 008, 010, 011) | every earlier 006 to 011 brief example still validates |
| [notification.v1.patch.json](notification.v1.patch.json), [examples/notification.*.example.json](examples) | merged into `contracts/approval/notification.v1.schema.json` | 010 examples and 014 examples validate |
| [audit-entry.v1.patch.json](audit-entry.v1.patch.json) | merged into the 001 audit entry schema | audit action coverage test |
| [error-codes.md](error-codes.md) | `services/api/app/core/errors.py` + `messages/*.json` | i18n parity for `errors.*` |

Example dates are illustrative; the real calendar dates are entered from official sources in `moment_calendar.yaml` (research R2).

Internal service functions (stable signatures, `services/api/app/planner/`):

- `MomentCalendar.current() -> CalendarVersion`; `resolve_occurrences(cal, custom, settings, from_month, months) -> list[Occurrence]`
- `PlanService.create(ctx, PlanCreate)`, `.get(ctx, plan_id)`, `.patch(ctx, plan_id, etag, PlanPatch)`, `.delete_draft(ctx, plan_id, etag)`, `.precheck(ctx, plan_id, etag)`, `.confirm(ctx, plan_id, etag, estimate_key)`, `.cancel(ctx, plan_id, etag)`, `.start_now(...)`, `.cancel_item(...)`, `.retry_item(...)`
- `PlanEstimator.estimate(ctx, plan) -> PlanEstimate`
- `PlanDispatcher.tick(now)`; `PlanReconciler.on_run_terminal(run)`, `.reconcile(plan)`
- `SeriesCheckService.compute(ctx, plan) -> SeriesCheck`
- `ReminderJob.run(now)`
- Additive hooks: `CampaignAdmission.admit(ctx, brief, *, origin: Literal["studio","plan","revision","recreate"]="studio", plan_link: PlanLink | None = None)`; `RunService.register_terminal_callback(fn)`; `NotificationService.create_if_absent(ctx_or_system, notification_id, kind, ...)`.

Web contract: Server Actions `lib/actions/planner/{get-calendar,get-settings,save-settings,list-custom-moments,save-custom-moment,delete-custom-moment,list-plans,create-plan,get-plan,patch-plan,delete-plan,estimate-plan,precheck-plan,confirm-plan,cancel-plan,start-item-now,cancel-item,retry-item,get-series-check}.ts`, each returning the 001 `ActionResult` envelope. `lib/demo/demo.config.ts` allowlist extension listed in research R15.
