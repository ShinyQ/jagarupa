"""T065 (US6), T069 (US7), T061 (US5), T071 demo limits, T018 candidate count."""

from __future__ import annotations

from datetime import timedelta

from app.planner import ports
from tests.campaign.conftest import wait_for
from tests.conftest import demo_client
from tests.planner.conftest import TENANT_A, PlannerEnv, next_month


def _doc(penv: PlannerEnv, plan: dict) -> dict:
    return penv.doc(TENANT_A, plan["planId"])


def _ledger_entries(penv: PlannerEnv, run_id: str) -> list[dict]:
    return [e for e in penv.cenv.env.ledger.entries.get(TENANT_A, []) if e.get("runId") == run_id]


# Edit and cancel ---------------------------------------------------------------------------


async def test_cancel_unstarted_items_creates_no_ledger_entry(penv: PlannerEnv):
    plan = await penv.confirm(await penv.create())
    before = sum(len(v) for v in penv.cenv.env.ledger.entries.values())
    async with penv.client() as client:
        res = await client.post(
            f"/api/v1/planner/plans/{plan['planId']}/cancel", headers={"If-Match": plan["etag"]}
        )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["state"] == "cancelled"
    assert body["items"][0]["state"] == "cancelled"
    assert sum(len(v) for v in penv.cenv.env.ledger.entries.values()) == before
    assert "plan.cancelled" in [a["action"] for a in penv.cenv.env.audit.entries]


async def test_cancel_running_item_refunds_through_ledger(penv: PlannerEnv):
    plan = await penv.confirm(await penv.create())
    doc = _doc(penv, plan)
    doc["items"][0]["startMode"] = "now"
    await penv.planner.dispatcher.tick()
    run_id = _doc(penv, plan)["items"][0]["latestRunId"]
    assert run_id
    async with penv.client() as client:
        fresh = (await client.get(f"/api/v1/planner/plans/{plan['planId']}")).json()
        item_id = fresh["items"][0]["itemId"]
        if fresh["items"][0]["state"] in ("queued", "running"):
            res = await client.post(
                f"/api/v1/planner/plans/{plan['planId']}/items/{item_id}/cancel",
                headers={"If-Match": fresh["etag"]},
            )
            assert res.status_code == 200, res.text
            assert res.json()["items"][0]["state"] == "cancelled"
    await wait_for(
        lambda: any(e["entryType"] in ("settle", "refund") for e in _ledger_entries(penv, run_id))
    )
    await wait_for(lambda: _doc(penv, plan)["items"][0].get("credits") is not None)
    entries = _ledger_entries(penv, run_id)
    reserved = sum(e["amount"] for e in entries if e["entryType"] == "reserve")
    credits = _doc(penv, plan)["items"][0]["credits"]
    assert credits["settled"] + credits["refunded"] == reserved


async def test_edit_non_editable_item_refused_and_look_change(penv: PlannerEnv):
    plan = await penv.create()
    item_id = plan["items"][0]["itemId"]
    doc = _doc(penv, plan)
    async with penv.client() as client:
        look = {**plan["seriesLook"], "useStorePhotos": True}
        res = await client.patch(
            f"/api/v1/planner/plans/{plan['planId']}",
            json={"seriesLook": look, "name": "Promo gajian"},
            headers={"If-Match": plan["etag"]},
        )
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["items"][0]["brief"]["useStorePhotos"] is True
        assert any(n["code"] == "SERIES_LOOK_CHANGED" for n in body["notices"])
        doc = _doc(penv, plan)
        doc["items"][0]["state"] = "running"
        etag = penv.repo.plans[(TENANT_A, plan["planId"])][1]
        res = await client.patch(
            f"/api/v1/planner/plans/{plan['planId']}",
            json={"removeItemIds": [item_id]},
            headers={"If-Match": etag},
        )
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "PLAN_ITEM_NOT_EDITABLE"


# Custom moments and settings ---------------------------------------------------------------


async def test_custom_moments_limits_and_in_use(penv: PlannerEnv):
    day = (penv.today() + timedelta(days=40)).isoformat()
    async with penv.client() as client:
        res = await client.post(
            "/api/v1/planner/custom-moments", json={"name": "Ulang tahun toko", "date": day}
        )
        assert res.status_code == 201, res.text
        cm = res.json()
        bad = await client.post(
            "/api/v1/planner/custom-moments",
            json={
                "name": "Bazar",
                "date": day,
                "endDate": (penv.today() + timedelta(days=60)).isoformat(),
            },
        )
        assert bad.status_code == 422
        assert bad.json()["error"]["code"] == "CUSTOM_MOMENT_INVALID"
        cal = (await client.get("/api/v1/planner/calendar", params={"from": day[:7]})).json()
        assert any(o.get("customMomentId") == cm["customMomentId"] for o in cal["occurrences"])
    month = day[:7]
    await penv.create(
        occurrences=[f"{cm['customMomentId']}:{day}"],
        period={"startMonth": month, "months": 1},
    )
    async with penv.client() as client:
        res = await client.delete(f"/api/v1/planner/custom-moments/{cm['customMomentId']}")
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "CUSTOM_MOMENT_IN_USE"


async def test_settings_roundtrip_and_calendar_period(penv: PlannerEnv):
    async with penv.client() as client:
        res = await client.put(
            "/api/v1/planner/settings",
            json={"timeZone": "Asia/Makassar", "province": "ID-BA", "momentReminders": False},
        )
        assert res.status_code == 200, res.text
        got = (await client.get("/api/v1/planner/settings")).json()
        assert got["timeZone"] == "Asia/Makassar" and got["province"] == "ID-BA"
        bad = await client.get("/api/v1/planner/calendar", params={"from": "2001-01"})
        assert bad.status_code == 422
        assert bad.json()["error"]["code"] == "PLANNER_PERIOD_INVALID"
        cal = await client.get("/api/v1/planner/calendar", params={"months": 3})
        assert cal.status_code == 200
        assert cal.json()["timeZone"] == "Asia/Makassar"


# Demo --------------------------------------------------------------------------------------


async def test_demo_refused_settings_and_custom_moments(penv: PlannerEnv):
    async with demo_client(penv.cenv.env) as client:
        res = await client.put(
            "/api/v1/planner/settings",
            json={"timeZone": "Asia/Jakarta", "province": None, "momentReminders": True},
        )
        assert res.status_code == 403
        assert res.json()["error"]["code"] == "DEMO_READ_ONLY"
        res = await client.post(
            "/api/v1/planner/custom-moments", json={"name": "x", "date": "2030-01-01"}
        )
        assert res.status_code == 403
        assert (await client.get("/api/v1/planner/calendar")).status_code == 200


def test_demo_item_cap_enforced(penv: PlannerEnv):
    from app.core.errors import JrError
    from app.tenancy.context import TenantContext

    service = penv.planner.plans
    tenant = penv.cenv.ctx().tenant
    demo_ctx = TenantContext.for_member(tenant, "u-demo", ["owner"], True, "r")
    try:
        service._too_many_items(demo_ctx, 4)
    except JrError as exc:
        assert exc.code == "DEMO_PLAN_LIMIT"
        assert exc.details == {"maxItems": 3, "maxActivePlans": 1}
    else:
        raise AssertionError("demo cap not enforced")


# Reminders ---------------------------------------------------------------------------------


class RecordingNotifications:
    def __init__(self) -> None:
        self.created: dict[str, dict] = {}

    async def create_if_absent(self, ctx, notification_id, kind, *, params, **refs):
        if notification_id in self.created:
            return False
        self.created[notification_id] = {"kind": kind, "params": params, **refs}
        return True


async def test_reminders_once_and_generic_custom_name(penv: PlannerEnv):
    recorder = RecordingNotifications()
    ports.register("notifications", recorder)
    day = (penv.today() + timedelta(days=5)).isoformat()
    async with penv.client() as client:
        await client.put(
            "/api/v1/planner/settings",
            json={"timeZone": "Asia/Jakarta", "province": None, "momentReminders": True},
        )
        await client.post(
            "/api/v1/planner/custom-moments", json={"name": "Rahasia toko", "date": day}
        )
    jobs = penv.planner.reminders
    first = await jobs.run(force=True)
    assert first >= 1
    assert await jobs.run(force=True) == 0
    kinds = {n["kind"] for n in recorder.created.values()}
    assert kinds == {"moment_upcoming"}
    for note in recorder.created.values():
        assert "Rahasia" not in str(note)
    custom = [n for n in recorder.created.values() if n.get("moment_id") == "custom"]
    assert custom and custom[0]["params"]["momentNameKey"] == "moments.custom.name"


async def test_reminders_off(penv: PlannerEnv):
    recorder = RecordingNotifications()
    ports.register("notifications", recorder)
    async with penv.client() as client:
        await client.put(
            "/api/v1/planner/settings",
            json={"timeZone": "Asia/Jakarta", "province": None, "momentReminders": False},
        )
    await penv.planner.reminders.run(force=True)
    assert not recorder.created


# Candidate count (006 additive) ------------------------------------------------------------


def test_candidate_count_caps_n():
    from app.campaign.admission import requested_n
    from app.campaign.models import CampaignBrief
    from app.campaign.profile import resolve_profile

    profile = resolve_profile(None)
    base = {
        "schemaVersion": 1,
        "productSkuClusterId": "sku-0123456789AB",
        "goal": "promo",
        "channels": ["ig_feed_4x5"],
        "languages": ["id"],
    }
    assert requested_n(CampaignBrief.model_validate(base), profile) == profile.n_default
    one = CampaignBrief.model_validate({**base, "candidateCount": 1})
    assert requested_n(one, profile) == 1
    four = CampaignBrief.model_validate({**base, "candidateCount": 4})
    assert requested_n(four, profile) == min(4, profile.n_default)


def test_next_month_helper():
    from datetime import date

    assert next_month(date(2026, 12, 3)) == "2027-01"


# Converge additions ------------------------------------------------------------------------


async def test_period_beyond_three_months_refused(penv: PlannerEnv):
    async with penv.client() as client:
        res = await client.post(
            "/api/v1/planner/plans",
            json={
                "brandId": await penv.brand_id(),
                "period": {"startMonth": next_month(penv.today(), 3), "months": 1},
                "occurrenceIds": [penv.payday(3)],
                "productSkuClusterIds": [penv.cenv.products[TENANT_A]["sku"]],
                "channels": ["ig_feed_4x5"],
            },
        )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "MOMENT_OUT_OF_PERIOD"


async def test_late_moment_is_plannable_with_start_now(penv: PlannerEnv):
    from datetime import date

    target = penv.payday()
    day = date.fromisoformat(target.split(":")[1])
    # One day before the moment: past the latest start (2 day buffer), date still ahead.
    penv.clock.set_local(day - timedelta(days=1), 9)
    plan = await penv.create(occurrences=[target], period={"startMonth": target[7:14], "months": 1})
    item = plan["items"][0]
    assert item["startMode"] == "now"
    assert item["window"]["latestStart"] >= (day - timedelta(days=1)).isoformat()


async def test_plan_cancel_audits_started_items(penv: PlannerEnv):
    plan = await penv.confirm(await penv.create())
    doc = _doc(penv, plan)
    doc["items"][0]["startMode"] = "now"
    await penv.planner.dispatcher.tick()
    stored = _doc(penv, plan)["items"][0]
    stored["state"] = "queued"
    etag = penv.repo.plans[(TENANT_A, plan["planId"])][1]
    async with penv.client() as client:
        res = await client.post(
            f"/api/v1/planner/plans/{plan['planId']}/cancel", headers={"If-Match": etag}
        )
    assert res.status_code == 200, res.text
    actions = [a["action"] for a in penv.cenv.env.audit.entries]
    assert "plan.item_cancelled" in actions and "plan.cancelled" in actions


async def test_waiting_credits_notifies_once(penv: PlannerEnv):
    from datetime import date

    recorder = RecordingNotifications()
    ports.register("notifications", recorder)
    plan = await penv.confirm(await penv.create())
    ctx = penv.ctx()
    ledger = penv.cenv.env.services.ledger
    available = (await ledger.summary(ctx))["available"]
    await ledger.reserve(ctx, "r-00000000000000000000000002", available)
    start = date.fromisoformat(_doc(penv, plan)["items"][0]["window"]["start"])
    penv.clock.set_local(start, 9)
    await penv.planner.dispatcher.tick()
    await penv.planner.dispatcher.tick()
    kinds = [n["kind"] for n in recorder.created.values()]
    assert kinds.count("plan_item_attention") == 1
