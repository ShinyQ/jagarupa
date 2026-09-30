"""PlanService: create, read, edit, estimate, pre-check, confirm, cancel, start now and retry
(feature 014, T037, T040, T047, T053, T057, T063, T064).

Tenant identity only from the `TenantContext`; plans, items, products, presets and references of
another tenant are not found. Confirmation neither reserves credits nor creates runs: the
dispatcher admits due items one at a time through the normal 006 admission (research R5).
"""

from __future__ import annotations

import logging
from datetime import date
from typing import TYPE_CHECKING, Any

from app.campaign import options
from app.campaign import plan as render_plan
from app.core.errors import JrError
from app.core.ids import iso
from app.core.telemetry import span
from app.db.errors import PreconditionFailed
from app.planner import briefs, estimate, occurrences, precheck
from app.planner.core import new_id
from app.planner.models import EDITABLE_STATES, FINISHED_STATES, STARTED_STATES, plan_view

if TYPE_CHECKING:
    from app.planner.core import PlannerCore
    from app.planner.models import ItemEdit, PlanCreate, PlanPatch, SeriesLook
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

MAX_DRAFT_PLANS = 10
LANGUAGES = ["id"]


class PlanService:
    def __init__(self, core: PlannerCore) -> None:
        self.core = core

    # Limits -----------------------------------------------------------------------------------

    def _limits(self, ctx: TenantContext) -> tuple[int, int]:
        if ctx.demo:
            return self.core.config.demo.max_items_per_plan, self.core.config.demo.max_active_plans
        limits = self.core.config.limits
        return limits.max_items_per_plan, limits.max_active_plans

    def _too_many_items(self, ctx: TenantContext, count: int) -> None:
        max_items, max_active = self._limits(ctx)
        if count <= max_items:
            return
        if ctx.demo:
            raise JrError(
                "DEMO_PLAN_LIMIT", details={"maxItems": max_items, "maxActivePlans": max_active}
            )
        raise JrError("PLAN_TOO_MANY_ITEMS", details={"max": max_items})

    async def _check_active_limit(self, ctx: TenantContext, exclude: str | None = None) -> None:
        max_items, max_active = self._limits(ctx)
        active = [
            d for d, _ in await self.core.repo.list_plans(ctx, "active") if d["id"] != exclude
        ]
        if len(active) < max_active:
            return
        if ctx.demo:
            raise JrError(
                "DEMO_PLAN_LIMIT", details={"maxItems": max_items, "maxActivePlans": max_active}
            )
        raise JrError("PLAN_LIMIT_REACHED", details={"max": max_active})

    # Occurrences ------------------------------------------------------------------------------

    def _period_bounds(self, period: dict[str, Any]) -> tuple[date, date]:
        return occurrences.month_range(period["startMonth"], int(period["months"]))

    def _check_period(self, period: dict[str, Any], today: date) -> None:
        start = (today.year, today.month)
        first = occurrences.parse_month(period["startMonth"])
        ahead = occurrences.months_between(start, first)
        limits = self.core.config.limits
        # FR-008: a plan covers at most `maxMonths` counted from the current month.
        if ahead < 0 or ahead + int(period["months"]) > limits.max_months:
            raise JrError("MOMENT_OUT_OF_PERIOD", details={"maxMonths": limits.max_months})
        if int(period["months"]) > limits.max_months:
            raise JrError("MOMENT_OUT_OF_PERIOD", details={"maxMonths": limits.max_months})

    async def _occurrences(
        self,
        ctx: TenantContext,
        ids: list[str],
        period: dict[str, Any],
        settings: dict[str, Any],
        today: date,
    ) -> list[occurrences.Occurrence]:
        custom = await self.core.repo.list_custom(ctx)
        start, end = self._period_bounds(period)
        out = []
        for occurrence_id in ids:
            occ = occurrences.find(
                self.core.calendar,
                occurrence_id,
                province=settings.get("province"),
                custom_moments=custom,
                buffer_days=self.core.buffer_days,
                custom_timing=self.core.custom_timing,
            )
            if occ is None:
                if occurrence_id.startswith("cm-"):
                    raise JrError("CUSTOM_MOMENT_NOT_FOUND")
                raise JrError("MOMENT_OUT_OF_PERIOD", details={"maxMonths": self._max_months})
            if occ.date_status == "unset" or occ.date is None:
                year = int(occurrence_id.rsplit(":", 1)[1][:4])
                raise JrError(
                    "MOMENT_DATE_UNSET", details={"momentId": occ.moment_id or "", "year": year}
                )
            # Past the latest start but not past the moment: plannable with "Buat sekarang".
            late = occ.date < today
            if not start <= occ.date <= end or late:
                raise JrError("MOMENT_OUT_OF_PERIOD", details={"maxMonths": self._max_months})
            out.append(occ)
        return out

    @property
    def _max_months(self) -> int:
        return self.core.config.limits.max_months

    # Items ------------------------------------------------------------------------------------

    @staticmethod
    def _check_channels(channels: list[str]) -> None:
        try:
            render_plan.skips_generation(channels)
        except KeyError as exc:
            raise JrError("VALIDATION_ERROR", details={"fields": {"channels": "unknown"}}) from exc

    async def _new_item(
        self,
        ctx: TenantContext,
        occ: occurrences.Occurrence,
        sku: str,
        channels: list[str],
        look: dict[str, Any],
        today: date,
    ) -> dict[str, Any]:
        brief = briefs.build_brief(occ, sku, channels, look, LANGUAGES, today)
        item: dict[str, Any] = {
            "itemId": new_id("pi"),
            "occurrenceId": occ.occurrence_id,
            "occurrenceDate": occ.date.isoformat() if occ.date else None,
            "dateStatus": occ.date_status,
            "productSkuClusterId": sku,
            "channels": list(dict.fromkeys(channels)),
            "brief": brief,
            "startMode": "scheduled",
            "window": self.core.window_for(occ, today),
            "state": "draft",
            "attempts": [],
            "retriesUsed": 0,
        }
        if occ.moment_id:
            item["momentId"] = occ.moment_id
        if occ.custom_moment_id:
            item["customMomentId"] = occ.custom_moment_id
        if occ.latest_start is not None and occ.latest_start < today:
            item["startMode"] = "now"
        await self._mark_issues(ctx, item)
        return item

    async def _mark_issues(self, ctx: TenantContext, item: dict[str, Any]) -> None:
        issue = await briefs.product_issue(self.core, ctx, item["brief"])
        issue = issue or briefs.engine_issue(self.core, ctx, item["brief"])
        attention = (item.get("attention") or {}).get("code")
        if issue:
            item["attention"] = {"code": issue}
        elif attention in ("PRODUCT_NOT_READY", "IMAGE_ENGINE_UNAVAILABLE"):
            item.pop("attention", None)

    @staticmethod
    def _pairs(doc: dict[str, Any]) -> set[tuple[str, str]]:
        return {
            (i["occurrenceId"], i["productSkuClusterId"])
            for i in doc.get("items", [])
            if i.get("state") != "cancelled"
        }

    async def _duplicate_notices(
        self, ctx: TenantContext, doc: dict[str, Any], items: list[dict[str, Any]]
    ) -> None:
        others: set[tuple[str, str]] = set()
        for other, _ in await self.core.repo.list_plans(ctx):
            if other["id"] != doc["id"] and other.get("state") in ("draft", "active"):
                others |= self._pairs(other)
        for item in items:
            if (item["occurrenceId"], item["productSkuClusterId"]) in others:
                self.core.add_notice(doc, "DUPLICATE_MOMENT_PRODUCT", item["itemId"])

    async def _look(self, ctx: TenantContext, look: SeriesLook | None) -> tuple[dict, list[str]]:
        if look is None:
            return await briefs.default_look(self.core, ctx), []
        return await briefs.check_look(self.core, ctx, look.model_dump(mode="json"))

    # Reads ------------------------------------------------------------------------------------

    def totals(self, doc: dict[str, Any]) -> dict[str, Any]:
        items = doc.get("items", [])
        done = sum(1 for i in items if i.get("state") in ("ready", "approved"))
        waiting = sum(
            1
            for i in items
            if i.get("state")
            in ("draft", "scheduled", "admitting", "waiting_credits", "queued", "running")
        )
        attention = sum(1 for i in items if i.get("state") in ("needs_attention", "missed"))
        credits = [i.get("credits") or {} for i in items]
        out: dict[str, Any] = {
            "creditsSettled": sum(int(c.get("settled", 0)) for c in credits),
            "creditsRefunded": sum(int(c.get("refunded", 0)) for c in credits),
            "idrActual": sum(int(c.get("idr", 0)) for c in credits),
            "done": done,
            "waiting": waiting,
            "attention": attention,
        }
        if doc.get("state") == "active":
            pending = sum(
                1
                for i in items
                if i.get("state") in ("scheduled", "admitting", "queued", "running")
            )
            minutes = pending * self.core.config.schedule.typical_item_minutes
            from datetime import timedelta

            from app.planner.core import iso_at

            out["expectedFinishAt"] = iso_at(self.core.now() + timedelta(minutes=minutes))
        return out

    def view(self, doc: dict[str, Any], etag: str) -> dict[str, Any]:
        out = plan_view(doc, etag)
        out["totals"] = self.totals(doc)
        # `queued` items whose run already started show as `running` (001 run registry).
        registry = self.core.runs.registry
        for item in out["items"]:
            if item["state"] == "queued" and item.get("latestRunId"):
                active = registry.get(doc.get("tenantId", ""), item["latestRunId"])
                if active is not None and active.started:
                    item["state"] = "running"
        return out

    async def get(self, ctx: TenantContext, plan_id: str) -> dict[str, Any]:
        from app.planner import reconcile

        doc, etag = await self.core.load(ctx, plan_id)
        if doc.get("state") == "active" and await reconcile.refresh_approvals(self.core, ctx, doc):
            saved = await self.core.mutate(
                ctx, plan_id, lambda fresh: reconcile.copy_approvals(doc, fresh)
            )
            if saved is not None:
                doc, etag = saved
        return self.view(doc, etag)

    async def list(self, ctx: TenantContext, state: str | None) -> dict[str, Any]:
        return {"items": [self.view(d, e) for d, e in await self.core.repo.list_plans(ctx, state)]}

    # Create and delete ------------------------------------------------------------------------

    async def create(self, ctx: TenantContext, body: PlanCreate) -> dict[str, Any]:
        ctx.require("runs.start")
        with span("jr.planner.create", tenant=ctx.tenant_id, demo=ctx.demo) as current:
            pairs = [(o, s) for o in body.occurrenceIds for s in body.productSkuClusterIds]
            self._too_many_items(ctx, len(pairs))
            drafts = await self.core.repo.list_plans(ctx, "draft")
            if len(drafts) >= MAX_DRAFT_PLANS:
                raise JrError("PLAN_LIMIT_REACHED", details={"max": MAX_DRAFT_PLANS})
            brand = await options.brand_or_none(ctx)
            if brand is None:
                raise JrError("BRAND_KIT_NONE")
            if body.brandId != brand.brand_id:
                raise JrError("NOT_FOUND")
            self._check_channels(list(body.channels))
            settings, _ = await self.core.settings_doc(ctx)
            tz = settings["timeZone"]
            today = self.core.today(tz)
            period = body.period.model_dump()
            self._check_period(period, today)
            occs = {
                o.occurrence_id: o
                for o in await self._occurrences(
                    ctx, list(body.occurrenceIds), period, settings, today
                )
            }
            look, notices = await self._look(ctx, body.seriesLook)
            now = iso()
            doc: dict[str, Any] = {
                "id": new_id("pl"),
                "name": body.name or default_name(period),
                "brandId": brand.brand_id,
                "state": "draft",
                "period": period,
                "calendarVersion": self.core.calendar.version,
                "timeZone": tz,
                "seriesLook": look,
                "items": [],
                "notices": [],
                "createdAt": now,
                "updatedAt": now,
                "createdBy": ctx.user_id,
                "nextDueAt": None,
            }
            for code in notices:
                self.core.add_notice(doc, code)
            for occurrence_id, sku in pairs:
                doc["items"].append(
                    await self._new_item(
                        ctx, occs[occurrence_id], sku, list(body.channels), look, today
                    )
                )
            await self._duplicate_notices(ctx, doc, doc["items"])
            etag = await self.core.repo.create_plan(ctx, doc)
            current.set_attribute("jagarupa.plan", doc["id"])
            current.set_attribute("jagarupa.items", len(doc["items"]))
            return self.view(doc, etag)

    async def delete_draft(self, ctx: TenantContext, plan_id: str, if_match: str) -> None:
        ctx.require("runs.start")
        doc, etag = await self.core.load(ctx, plan_id)
        if doc.get("state") != "draft":
            raise JrError("PLAN_NOT_EDITABLE", details={"state": doc.get("state")})
        if if_match != etag:
            raise JrError("PLAN_STALE", details={"etag": etag})
        try:
            await self.core.repo.delete_plan(ctx, plan_id, etag)
        except PreconditionFailed as exc:
            raise JrError("PLAN_STALE") from exc

    # Edit -------------------------------------------------------------------------------------

    async def _editable(
        self, ctx: TenantContext, plan_id: str, if_match: str
    ) -> tuple[dict[str, Any], str]:
        ctx.require("runs.start")
        doc, etag = await self.core.load(ctx, plan_id)
        if doc.get("state") not in ("draft", "active"):
            raise JrError("PLAN_NOT_EDITABLE", details={"state": doc.get("state")})
        if if_match != etag:
            raise JrError("PLAN_STALE", details={"etag": etag})
        return doc, etag

    def _editable_item(self, doc: dict[str, Any], item_id: str) -> dict[str, Any]:
        item = self.core.item(doc, item_id)
        if item.get("state") not in EDITABLE_STATES:
            raise JrError("PLAN_ITEM_NOT_EDITABLE", details={"state": item.get("state")})
        return item

    async def _apply_edit(
        self, ctx: TenantContext, doc: dict[str, Any], edit: ItemEdit, today: date
    ) -> None:
        item = self._editable_item(doc, edit.itemId)
        brief = dict(item["brief"])
        if edit.brief is not None:
            incoming = edit.brief.model_dump(mode="json", exclude_none=True)
            if incoming.get("productSkuClusterId") != item["productSkuClusterId"]:
                raise JrError("VALIDATION_ERROR", details={"fields": {"brief": "product_changed"}})
            brief = incoming
        if edit.channels is not None:
            self._check_channels(list(edit.channels))
            brief["channels"] = list(dict.fromkeys(edit.channels))
        if edit.confirmedMajorRuleIds is not None:
            item["confirmedMajorRuleIds"] = list(dict.fromkeys(edit.confirmedMajorRuleIds))
        if item.get("confirmedMajorRuleIds"):
            brief["confirmedMajorRuleIds"] = item["confirmedMajorRuleIds"]
        brief = briefs.apply_look(brief, doc["seriesLook"])
        item["brief"] = briefs.validate_item_brief(brief, today)
        item["channels"] = list(item["brief"]["channels"])
        if edit.startMode is not None:
            item["startMode"] = edit.startMode
        await self._mark_issues(ctx, item)
        confirmed = (item.get("estimate") or {}).get("maxCredits")
        if item.get("state") != "draft" and confirmed is not None:
            # FR-043: a cost the owner has not seen needs a new confirmation.
            from app.campaign.admission import profile_for
            from app.campaign.profile import resolve_profile

            brand = await options.brand_or_none(ctx)
            priced = await estimate.item_quote(
                self.core, ctx, item["brief"], profile_for(resolve_profile(None), brand)
            )
            if priced.get("maxCredits", 0) > int(confirmed):
                item["state"] = "draft"

    async def patch(
        self, ctx: TenantContext, plan_id: str, if_match: str, body: PlanPatch
    ) -> dict[str, Any]:
        doc, etag = await self._editable(ctx, plan_id, if_match)
        settings, _ = await self.core.settings_doc(ctx)
        today = self.core.today(settings["timeZone"])
        added = removed = edited = 0
        look_changed = False
        if body.name is not None:
            doc["name"] = body.name
        for item_id in body.removeItemIds or []:
            self._editable_item(doc, item_id)
            doc["items"] = [i for i in doc["items"] if i["itemId"] != item_id]
            removed += 1
        if body.seriesLook is not None:
            look, notices = await briefs.check_look(
                self.core, ctx, body.seriesLook.model_dump(mode="json")
            )
            if look != doc["seriesLook"]:
                look["changedAt"] = iso()
                doc["seriesLook"] = {k: v for k, v in look.items() if k != "changedAt"}
                look_changed = True
                for item in doc["items"]:
                    if self.core.unstarted(item):
                        item["brief"] = briefs.apply_look(item["brief"], doc["seriesLook"])
                self.core.add_notice(doc, "SERIES_LOOK_CHANGED")
                doc["seriesCheckStale"] = True
            for code in notices:
                self.core.add_notice(doc, code)
        for edit in body.editItems or []:
            await self._apply_edit(ctx, doc, edit, today)
            edited += 1
        new_occ = list(body.addOccurrenceIds or [])
        new_sku = list(body.addProductSkuClusterIds or [])
        if new_occ or new_sku:
            occ_ids = new_occ or sorted({i["occurrenceId"] for i in doc["items"]})
            skus = new_sku or sorted({i["productSkuClusterId"] for i in doc["items"]})
            occs = {
                o.occurrence_id: o
                for o in await self._occurrences(ctx, occ_ids, doc["period"], settings, today)
            }
            existing = self._pairs(doc)
            channels = list(doc["items"][0]["channels"]) if doc["items"] else ["ig_feed_4x5"]
            fresh = []
            for occurrence_id in occ_ids:
                for sku in skus:
                    if (occurrence_id, sku) in existing:
                        if new_occ and new_sku:
                            raise JrError(
                                "PLAN_ITEM_DUPLICATE", details={"occurrenceId": occurrence_id}
                            )
                        continue
                    fresh.append(
                        await self._new_item(
                            ctx, occs[occurrence_id], sku, channels, doc["seriesLook"], today
                        )
                    )
            await self._duplicate_notices(ctx, doc, fresh)
            doc["items"].extend(fresh)
            added = len(fresh)
        live = [i for i in doc["items"] if i.get("state") != "cancelled"]
        if not doc["items"]:
            raise JrError("VALIDATION_ERROR", details={"fields": {"removeItemIds": "all_items"}})
        self._too_many_items(ctx, len(live))
        self.core.refresh_schedule(doc)
        etag = await self.core.save(ctx, doc, etag)
        if doc["state"] == "active":
            await self.core.audit.record(
                ctx,
                "plan.edited",
                target=f"plan:{plan_id}",
                after={
                    "planId": plan_id,
                    "added": added,
                    "removed": removed,
                    "edited": edited,
                    "seriesLookChanged": look_changed,
                },
            )
            self.core.kick()
        return self.view(doc, etag)

    # Estimate, pre-check, confirm -------------------------------------------------------------

    async def estimate(self, ctx: TenantContext, plan_id: str) -> dict[str, Any]:
        doc, _ = await self.core.load(ctx, plan_id)
        with span("jr.planner.estimate", tenant=ctx.tenant_id, plan=plan_id):
            return await estimate.estimate_plan(self.core, ctx, doc)

    async def precheck(self, ctx: TenantContext, plan_id: str, if_match: str) -> dict[str, Any]:
        doc, etag = await self._editable(ctx, plan_id, if_match)
        with span("jr.planner.precheck", tenant=ctx.tenant_id, plan=plan_id):
            await precheck.precheck_plan(self.core, ctx, doc)
        etag = await self.core.save(ctx, doc, etag)
        return self.view(doc, etag)

    async def confirm(
        self, ctx: TenantContext, plan_id: str, if_match: str, estimate_key: str
    ) -> dict[str, Any]:
        doc, etag = await self._editable(ctx, plan_id, if_match)
        drafts = [i for i in doc["items"] if i.get("state") == "draft"]
        if not drafts:
            raise JrError("PLAN_NOT_EDITABLE", details={"state": doc["state"]})
        with span("jr.planner.confirm", tenant=ctx.tenant_id, plan=plan_id) as current:
            if doc["state"] == "draft":
                await self._check_active_limit(ctx, exclude=plan_id)
            self._too_many_items(ctx, len([i for i in doc["items"] if i["state"] != "cancelled"]))
            settings, _ = await self.core.settings_doc(ctx)
            tz = settings["timeZone"]
            today = self.core.today(tz)
            from app.planner.reconcile import apply_calendar_drift

            apply_calendar_drift(self.core, doc, today)
            for item in drafts:
                await self._mark_issues(ctx, item)
            await precheck.precheck_plan(self.core, ctx, doc)
            priced = await estimate.estimate_plan(self.core, ctx, doc)
            if priced["estimateKey"] != estimate_key:
                raise JrError("PLAN_ESTIMATE_STALE")
            not_ready = [
                i["itemId"]
                for i in drafts
                if estimate.item_estimate(priced, i["itemId"]) is None
                or (i.get("attention") or {}).get("code")
                in (
                    "PRODUCT_NOT_READY",
                    "IMAGE_ENGINE_UNAVAILABLE",
                    "BRAND_KIT_NONE",
                    "MOMENT_REMOVED",
                )
                or date.fromisoformat(i["window"]["latestStart"]) < today
            ]
            if not_ready:
                raise JrError("PLAN_ITEMS_NOT_READY", details={"itemIds": not_ready})
            blocked = [
                i["itemId"]
                for i in drafts
                if precheck.blockers(i) or (i.get("precheck") or {}).get("g1") == "block"
            ]
            if blocked:
                raise JrError("PLAN_PRECHECK_BLOCKED", details={"itemIds": blocked})
            majors = [i["itemId"] for i in drafts if precheck.unconfirmed_majors(i)]
            if majors:
                raise JrError("PLAN_MAJOR_UNCONFIRMED", details={"itemIds": majors})
            ordered = estimate.dispatch_order(drafts)
            first = estimate.item_estimate(priced, ordered[0]["itemId"]) or {"maxCredits": 0}
            if priced["availableCredits"] < first["maxCredits"]:
                raise JrError(
                    "PLAN_CREDITS_INSUFFICIENT",
                    details={
                        "available": priced["availableCredits"],
                        "required": first["maxCredits"],
                    },
                )
            confirmed_majors: list[str] = []
            for item in drafts:
                item["estimate"] = estimate.item_estimate(priced, item["itemId"])
                item["state"] = "scheduled"
                item.pop("attention", None)
                confirmed_majors.extend(item.get("confirmedMajorRuleIds") or [])
            doc["estimate"] = priced
            doc["timeZone"] = tz
            if doc["state"] == "draft":
                doc["state"] = "active"
                doc["confirmedAt"] = iso()
                doc["confirmedBy"] = ctx.user_id
            doc["ownerUserId"] = doc.get("ownerUserId") or ctx.user_id
            self.core.refresh_schedule(doc)
            etag = await self.core.save(ctx, doc, etag)
            after: dict[str, Any] = {
                "planId": plan_id,
                "itemCount": len(drafts),
                "maxCredits": priced["maxCredits"],
                "typicalIdr": priced["typicalIdr"],
                "calendarVersion": doc["calendarVersion"],
            }
            if confirmed_majors:
                after["confirmedMajorRuleIds"] = sorted(set(confirmed_majors))
            await self.core.audit.record(
                ctx, "plan.confirmed", target=f"plan:{plan_id}", after=after
            )
            current.set_attribute("jagarupa.items", len(drafts))
            current.set_attribute("jagarupa.outcome", "confirmed")
        self.core.kick()
        return self.view(doc, etag)

    # Cancel -----------------------------------------------------------------------------------

    async def _cancel_run(self, ctx: TenantContext, run_id: str | None) -> bool:
        if not run_id:
            return False
        try:
            await self.core.runs.cancel(ctx, run_id)
        except JrError as exc:
            if exc.code in ("RUN_NOT_CANCELLABLE", "NOT_FOUND"):
                return False
            raise
        return True

    async def cancel(self, ctx: TenantContext, plan_id: str, if_match: str) -> dict[str, Any]:
        ctx.require("runs.cancel")
        doc, etag = await self._editable(ctx, plan_id, if_match)
        cancelled = started = 0
        started_runs: list[tuple[str, str]] = []
        with span("jr.planner.cancel", tenant=ctx.tenant_id, plan=plan_id):
            for item in doc["items"]:
                state = item.get("state")
                if state in STARTED_STATES:
                    await self._cancel_run(ctx, item.get("latestRunId"))
                    started += 1
                    if item.get("latestRunId"):
                        started_runs.append((item["itemId"], item["latestRunId"]))
                elif state in FINISHED_STATES or state == "cancelled":
                    continue
                item.pop("claim", None)
                item["state"] = "cancelled"
                cancelled += 1
            doc["state"] = "cancelled"
            doc["cancelledAt"] = iso()
            doc["cancelledBy"] = ctx.user_id
            self.core.refresh_schedule(doc)
            etag = await self.core.save(ctx, doc, etag)
        await self.core.audit.record(
            ctx,
            "plan.cancelled",
            target=f"plan:{plan_id}",
            after={
                "planId": plan_id,
                "cancelledItems": cancelled,
                "startedItemsCancelled": started,
            },
        )
        for item_id, run_id in started_runs:
            await self.core.audit.record(
                ctx,
                "plan.item_cancelled",
                target=f"plan:{plan_id}",
                after={"planId": plan_id, "itemId": item_id, "runId": run_id},
            )
        return self.view(doc, etag)

    async def cancel_item(
        self, ctx: TenantContext, plan_id: str, item_id: str, if_match: str
    ) -> dict[str, Any]:
        ctx.require("runs.cancel")
        doc, etag = await self._editable(ctx, plan_id, if_match)
        item = self.core.item(doc, item_id)
        state = item.get("state")
        if state in FINISHED_STATES or state == "cancelled":
            raise JrError("PLAN_ITEM_NOT_EDITABLE", details={"state": state})
        run_id = item.get("latestRunId") if state in STARTED_STATES else None
        if run_id:
            await self._cancel_run(ctx, run_id)
        item.pop("claim", None)
        item["state"] = "cancelled"
        self.core.refresh_schedule(doc)
        etag = await self.core.save(ctx, doc, etag)
        if run_id:
            await self.core.audit.record(
                ctx,
                "plan.item_cancelled",
                target=f"plan:{plan_id}",
                after={"planId": plan_id, "itemId": item_id, "runId": run_id},
            )
        elif doc["state"] == "active":
            await self.core.audit.record(
                ctx,
                "plan.edited",
                target=f"plan:{plan_id}",
                after={
                    "planId": plan_id,
                    "added": 0,
                    "removed": 0,
                    "edited": 1,
                    "seriesLookChanged": False,
                },
            )
        return self.view(doc, etag)

    # Start now and retry ----------------------------------------------------------------------

    async def _active_item(
        self, ctx: TenantContext, plan_id: str, item_id: str, if_match: str
    ) -> tuple[dict[str, Any], str, dict[str, Any]]:
        doc, etag = await self._editable(ctx, plan_id, if_match)
        if doc["state"] != "active":
            raise JrError("PLAN_NOT_EDITABLE", details={"state": doc["state"]})
        return doc, etag, self.core.item(doc, item_id)

    async def start_now(
        self, ctx: TenantContext, plan_id: str, item_id: str, if_match: str
    ) -> dict[str, Any]:
        doc, etag, item = await self._active_item(ctx, plan_id, item_id, if_match)
        allowed = ("scheduled", "waiting_credits", "missed", "needs_attention")
        attention = (item.get("attention") or {}).get("code")
        if item.get("state") not in allowed or attention == "PLAN_ESTIMATE_CHANGED":
            raise JrError("PLAN_ITEM_NOT_EDITABLE", details={"state": item.get("state")})
        today = self.core.today(doc.get("timeZone") or "Asia/Jakarta")
        self._make_due(item, today)
        self.core.refresh_schedule(doc)
        etag = await self.core.save(ctx, doc, etag)
        self.core.kick()
        return self.view(doc, etag)

    @staticmethod
    def _make_due(item: dict[str, Any], today: date) -> None:
        item["state"] = "scheduled"
        item["startMode"] = "now"
        item.pop("attention", None)
        window = dict(item["window"])
        window["start"] = today.isoformat()
        if date.fromisoformat(window["latestStart"]) < today:
            window["latestStart"] = today.isoformat()
        item["window"] = window

    async def retry(
        self, ctx: TenantContext, plan_id: str, item_id: str, if_match: str, estimate_key: str
    ) -> dict[str, Any]:
        doc, etag, item = await self._active_item(ctx, plan_id, item_id, if_match)
        allowed = ("ready", "approved", "changes_requested", "needs_attention", "missed")
        if item.get("state") not in allowed:
            raise JrError("PLAN_ITEM_NOT_EDITABLE", details={"state": item.get("state")})
        priced = await estimate.estimate_plan(self.core, ctx, doc)
        if priced["estimateKey"] != estimate_key:
            raise JrError("PLAN_ESTIMATE_STALE")
        fresh = estimate.item_estimate(priced, item_id)
        if fresh is None:
            raise JrError("PLAN_ITEMS_NOT_READY", details={"itemIds": [item_id]})
        recreate = item.get("state") in FINISHED_STATES
        item["estimate"] = fresh
        item["retriesUsed"] = 0
        item["nextOrigin"] = "recreate" if recreate else "plan"
        today = self.core.today(doc.get("timeZone") or "Asia/Jakarta")
        self._make_due(item, today)
        doc["seriesCheckStale"] = True
        self.core.refresh_schedule(doc)
        etag = await self.core.save(ctx, doc, etag)
        self.core.kick()
        return self.view(doc, etag)


def default_name(period: dict[str, Any]) -> str:
    year, month = occurrences.parse_month(period["startMonth"])
    months = int(period["months"])
    if months == 1:
        return f"Rencana promo {month:02d}/{year}"
    ey, em = occurrences.month_add(year, month, months - 1)
    return f"Rencana promo {month:02d}/{year} sampai {em:02d}/{ey}"
