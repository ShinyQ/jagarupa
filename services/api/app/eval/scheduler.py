"""Eval scheduler (feature 016 T034, T043, T094, FR-009, FR-031).

A lifespan task in the single api replica, ticking every 60 s:

- weekly full eval run from the `eval_schedule` document (5-field cron in the configured timezone,
  default Monday 02:00 Asia/Jakarta), skipped while paused or while another eval run is active;
- post-deploy must-refuse suite: when `CODE_VERSION` has no `eg-<codeVersion>` gate yet, start the
  suite after the configured delay and retry within the 10 minute window;
- monthly purge of `eval_result` documents older than the retention (365 days).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.core.errors import JrError
from app.core.ids import iso, utcnow
from app.eval.context import DEPLOY_ACTOR, SCHEDULER_ACTOR, platform_context
from app.eval.runner import PLACEHOLDER_CODE_VERSION, EvalService, code_version

logger = logging.getLogger(__name__)

# A weekly slot missed by a restart still starts within this window (off-hours runs only).
WEEKLY_CATCH_UP_SECONDS = 6 * 3600

_RANGES = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))


def _field(spec: str, low: int, high: int) -> frozenset[int]:
    values: set[int] = set()
    for part in spec.split(","):
        step = 1
        if "/" in part:
            part, raw_step = part.split("/", 1)
            step = int(raw_step)
            if step < 1:
                raise ValueError("cron step must be positive")
        if part == "*":
            start, end = low, high
        elif "-" in part:
            a, b = part.split("-", 1)
            start, end = int(a), int(b)
        else:
            start = int(part)
            end = high if step > 1 else start
        if start < low or end > high or start > end:
            raise ValueError(f"cron value out of range: {part}")
        values.update(range(start, end + 1, step))
    return frozenset(values)


@dataclass(frozen=True)
class Cron:
    """Minimal 5-field cron (minute hour day-of-month month day-of-week) with `*`, lists, ranges
    and steps; day of week 0 or 7 is Sunday. Day-of-month and day-of-week combine like Vixie cron
    (either matches when both are restricted)."""

    minutes: frozenset[int]
    hours: frozenset[int]
    days: frozenset[int]
    months: frozenset[int]
    weekdays: frozenset[int]
    dom_any: bool
    dow_any: bool

    @classmethod
    def parse(cls, expr: str) -> Cron:
        parts = expr.split()
        if len(parts) != 5:
            raise ValueError("cron needs 5 fields")
        fields = [_field(p, lo, hi) for p, (lo, hi) in zip(parts, _RANGES, strict=True)]
        weekdays = frozenset(0 if d == 7 else d for d in fields[4])
        return cls(
            fields[0], fields[1], fields[2], fields[3], weekdays, parts[2] == "*", parts[4] == "*"
        )

    def _day_ok(self, at: datetime) -> bool:
        dom = at.day in self.days
        dow = (at.isoweekday() % 7) in self.weekdays
        if self.dom_any and self.dow_any:
            return True
        if self.dom_any:
            return dow
        if self.dow_any:
            return dom
        return dom or dow

    def matches(self, at: datetime) -> bool:
        return (
            at.minute in self.minutes
            and at.hour in self.hours
            and at.month in self.months
            and self._day_ok(at)
        )

    def next_after(self, at: datetime, horizon_days: int = 366) -> datetime | None:
        """First matching minute strictly after `at` (same timezone), within the horizon."""
        current = at.replace(second=0, microsecond=0) + timedelta(minutes=1)
        end = at + timedelta(days=horizon_days)
        while current <= end:
            if current.month not in self.months:
                first = current.replace(day=1, hour=0, minute=0)
                current = (first + timedelta(days=32)).replace(day=1)
            elif not self._day_ok(current):
                current = current.replace(hour=0, minute=0) + timedelta(days=1)
            elif current.hour not in self.hours:
                current = current.replace(minute=0) + timedelta(hours=1)
            elif current.minute not in self.minutes:
                current += timedelta(minutes=1)
            else:
                return current
        return None


def schedule_view(doc: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    tz = ZoneInfo(doc["timezone"])
    local = (now or utcnow()).astimezone(tz)
    nxt = None if doc.get("paused") else Cron.parse(doc["cron"]).next_after(local)
    return {
        "cron": doc["cron"],
        "timezone": doc["timezone"],
        "paused": bool(doc.get("paused")),
        "nextAt": iso(nxt) if nxt else None,
    }


class EvalScheduler:
    def __init__(self, service: EvalService) -> None:
        self.service = service
        self.repo = service.repo
        self.config = service.config
        self._task: asyncio.Task[None] | None = None
        self._started_at: datetime | None = None
        self._last_weekly_tick: datetime | None = None
        self._last_weekly_tick: datetime | None = None

    async def schedule(self) -> dict[str, Any]:
        doc = await self.repo.get_schedule()
        if doc is None:
            doc = {
                "cron": self.config.schedule.cron,
                "timezone": self.config.schedule.timezone,
                "paused": False,
                "pausedBy": None,
                "pausedAt": None,
                "lastScheduledAt": None,
                "lastGateCodeVersion": None,
                "lastPurgeAt": None,
            }
            await self.repo.put_schedule(doc)
        return doc

    async def set_paused(self, paused: bool, user_id: str, request_id: str = "") -> dict[str, Any]:
        doc = await self.schedule()
        doc.update(
            paused=paused, pausedBy=user_id if paused else None, pausedAt=iso() if paused else None
        )
        await self.repo.put_schedule(doc)
        await self.service.services.audit.record(
            platform_context(user_id, request_id),
            "eval.schedule_paused" if paused else "eval.schedule_resumed",
            target="eval_schedule",
            after={"paused": paused},
        )
        return schedule_view(doc)

    # Loop ------------------------------------------------------------------------------------

    def start(self) -> None:
        if self._task is None:
            self._started_at = utcnow()
            self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
            self._task = None

    async def _loop(self) -> None:
        await self.service.recover()
        while True:
            try:
                await self.tick(utcnow())
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001 - the scheduler never stops the api
                logger.exception("eval scheduler tick failed")
            await asyncio.sleep(self.config.schedule.tick_seconds)

    async def tick(self, now: datetime) -> list[str]:
        """One scheduler pass; returns the actions taken (for logs and tests)."""
        actions: list[str] = []
        doc = await self.schedule()
        if await self._post_deploy(doc, now):
            actions.append("post_deploy")
        if await self._weekly(doc, now):
            actions.append("scheduled")
        if await self._purge(doc, now):
            actions.append("purge")
        return actions

    async def _start(self, suite: str, trigger: str, actor: str, version: str | None) -> bool:
        try:
            await self.service.start(suite, version, trigger, actor)
        except JrError as exc:
            logger.info("eval %s run not started: %s", trigger, exc.code)
            return False
        return True

    async def _post_deploy(self, doc: dict[str, Any], now: datetime) -> bool:
        version = code_version(self.service.settings.code_version)
        if version == PLACEHOLDER_CODE_VERSION or doc.get("lastGateCodeVersion") == version:
            return False
        started = self._started_at or now
        elapsed = (now - started).total_seconds()
        if elapsed < self.config.post_deploy.delay_seconds:
            return False
        if (
            elapsed
            > self.config.post_deploy.delay_seconds + self.config.post_deploy.retry_window_seconds
        ):
            return False
        if await self.repo.get_gate(version) is not None:
            doc["lastGateCodeVersion"] = version
            await self.repo.put_schedule(doc)
            return False
        # Must-refuse makes no image call, so it runs on the latest version even if unreleased.
        latest = self.service.golden.latest()
        if not await self._start(
            "must_refuse", "post_deploy", DEPLOY_ACTOR, latest.version if latest else None
        ):
            return False
        doc["lastGateCodeVersion"] = version
        await self.repo.put_schedule(doc)
        return True

    async def _weekly(self, doc: dict[str, Any], now: datetime) -> bool:
        if doc.get("paused"):
            return False
        # Every cron minute since the previous tick (or within the catch-up window after a
        # restart) counts, so a slow tick or a restart over the slot does not skip the week.
        zone = ZoneInfo(doc["timezone"])
        local = now.astimezone(zone).replace(second=0, microsecond=0)
        earliest = local - timedelta(seconds=WEEKLY_CATCH_UP_SECONDS)
        since = self._last_weekly_tick or earliest
        since = max(since.astimezone(zone), earliest)
        self._last_weekly_tick = local
        cron = Cron.parse(doc["cron"])
        due = None
        minute = local
        while minute > since:
            if cron.matches(minute):
                due = minute
                break
            minute -= timedelta(minutes=1)
        if due is None:
            return False
        slot = iso(due)
        if (doc.get("lastScheduledAt") or "") >= slot:
            return False
        doc["lastScheduledAt"] = slot
        await self.repo.put_schedule(doc)
        released = self.service.golden.latest_released()
        if released is None:
            logger.info("weekly eval skipped: no released golden set version")
            return False
        return await self._start("full", "scheduled", SCHEDULER_ACTOR, released.version)

    async def _purge(self, doc: dict[str, Any], now: datetime) -> bool:
        last = doc.get("lastPurgeAt")
        if last and (now - datetime.fromisoformat(last.replace("Z", "+00:00"))).days < 30:
            return False
        before = iso(now - timedelta(days=self.config.result_days))
        removed = await self.repo.purge_results(before)
        doc["lastPurgeAt"] = iso(now)
        await self.repo.put_schedule(doc)
        if removed:
            logger.info("eval purge removed %d results older than %s", removed, before)
        return True
