"""Campaign progress to frozen run events (T013, research R12, FR-016, FR-059).

`CampaignEmitter` wraps the 001 event writer (`ExecutionContext.emit`: monotonic seq, Cosmos
persist, then live fan-out) and builds payloads of the eight campaign event types plus
`run.progress` steps and the non-terminal `guardrail.blocked` G3 notice. Payloads carry ids, enums,
counts, i18n keys and blob paths relative to the tenant root only: no tenant ids, prompts, user
free text or URLs (`contracts/events/run-event.v1.schema.json`).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

Emit = Callable[[str, dict[str, Any]], Awaitable[Any]]

AGENTS: tuple[str, ...] = (
    "brief",
    "brand_knowledge",
    "references",
    "art_director",
    "image",
    "composite",
    "pick",
    "refine_final",
    "guardian",
    "copywriter",
    "composer",
    "final_gate",
    "save",
)
STATUSES: tuple[str, ...] = ("started", "completed", "skipped", "retrying", "failed")
PROGRESS_STEPS: tuple[str, ...] = (
    "admitted",
    "draft_stage",
    "awaiting_pick",
    "refine",
    "copy",
    "compose",
    "save",
)
DEPLOYMENTS = frozenset({"chat", "chat-fallback", "vision-judge", "none"})
# 007 Guardian phases narrated on the timeline (agent.step `phase`).
GUARDIAN_PHASES = frozenset({"code", "text", "vision_first", "vision_final"})
MAX_PARAMS = 8
_URL_MARKERS = ("://", "sig=", "?se=", "base64,")


@dataclass
class ProgressEvent:
    """One frozen event produced by an executor (`ctx.yield_output`) and appended by the run
    kind in order."""

    type: str
    data: dict[str, Any]


def _clean(data: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in data.items() if v is not None}


def safe_params(params: dict[str, Any] | None) -> dict[str, str | int | float | bool] | None:
    """At most 8 scalar params; strings are ids, enums or counts (bounded), never URLs."""
    if not params:
        return None
    out: dict[str, str | int | float | bool] = {}
    for key, value in params.items():
        if value is None or len(out) >= MAX_PARAMS:
            continue
        if isinstance(value, bool | int | float):
            out[key] = value
            continue
        text = str(value)
        if len(text) > 64 or any(m in text for m in _URL_MARKERS):
            raise ValueError(f"event param {key!r} must be an id, enum or count")
        out[key] = text
    return out or None


def _ref(ref: str | None) -> str | None:
    if ref is None:
        return None
    if any(m in ref for m in _URL_MARKERS) or ref.startswith(("/", "t-")):
        raise ValueError("event refs are blob paths relative to the tenant root")
    return ref


def agent_step_data(
    agent: str,
    status: str,
    *,
    params: dict[str, Any] | None = None,
    loop: int | None = None,
    candidate_index: int | None = None,
    deployment: str | None = None,
    degraded: bool | None = None,
    duration_ms: int | None = None,
    reason_code: str | None = None,
    phase: str | None = None,
) -> dict[str, Any]:
    if agent not in AGENTS or status not in STATUSES:
        raise ValueError(f"unknown agent step {agent}.{status}")
    if deployment is not None and deployment not in DEPLOYMENTS:
        raise ValueError(f"unknown deployment {deployment}")
    return _clean(
        {
            "agent": agent,
            "status": status,
            "messageKey": f"timeline.agent.{agent}.{status}",
            "params": safe_params(params),
            "loop": loop,
            "candidateIndex": candidate_index,
            "deployment": deployment,
            "degraded": degraded,
            "durationMs": max(0, int(duration_ms)) if duration_ms is not None else None,
            "reasonCode": reason_code,
            "phase": phase if phase in GUARDIAN_PHASES else None,
        }
    )


def progress_data(step: str, *, percent: int | None = None, ref: str | None = None) -> dict:
    if step not in PROGRESS_STEPS:
        raise ValueError(f"unknown campaign progress step {step}")
    return _clean(
        {
            "step": f"campaign.{step}",
            "messageKey": f"timeline.progress.{step}",
            "percent": percent,
            "ref": _ref(ref),
        }
    )


def _escalated(verdict: dict[str, Any]) -> bool | None:
    judges = verdict.get("judges")
    if not judges:
        return None
    return any(j.get("role") == "final" and j.get("status") != "skipped" for j in judges)


def counts(findings: list[Any]) -> dict[str, int]:
    out = {"blocker": 0, "major": 0, "minor": 0, "info": 0}
    for finding in findings:
        severity = finding.severity if hasattr(finding, "severity") else finding["severity"]
        out[severity.lower()] += 1
    return out


class CampaignEmitter:
    """Builds and appends campaign events. `emit` is the run's event writer; tests pass a
    collector and validate every payload against the frozen schema."""

    def __init__(self, emit: Emit) -> None:
        self._emit = emit

    async def send(self, event: ProgressEvent) -> None:
        await self._emit(event.type, event.data)

    # Builders (return ProgressEvent so executors can yield them through the workflow) ------

    @staticmethod
    def agent_step_event(agent: str, status: str, **kwargs: Any) -> ProgressEvent:
        return ProgressEvent("agent.step", agent_step_data(agent, status, **kwargs))

    @staticmethod
    def progress_event(step: str, **kwargs: Any) -> ProgressEvent:
        return ProgressEvent("run.progress", progress_data(step, **kwargs))

    @staticmethod
    def candidate_ready_event(
        *,
        candidate_id: str,
        index: int,
        loop: int,
        stage: str,
        path: str,
        ref: str,
        preset_id: str,
        composited: bool,
        generation_id: str | None = None,
        safety: str | None = None,
        reference_count: int | None = None,
    ) -> ProgressEvent:
        return ProgressEvent(
            "candidate.ready",
            _clean(
                {
                    "candidateId": candidate_id,
                    "index": index,
                    "loop": loop,
                    "stage": stage,
                    "path": path,
                    "generationId": generation_id,
                    "ref": _ref(ref),
                    "presetId": preset_id,
                    "composited": composited,
                    "safety": safety if safety in ("pass", "needs_review") else None,
                    "referenceCount": reference_count,
                }
            ),
        )

    @staticmethod
    def pick_requested_event(
        candidate_ids: list[str], n: int, expires_at: str, n_reason: str | None = None
    ) -> ProgressEvent:
        return ProgressEvent(
            "pick.requested",
            _clean(
                {
                    "candidateIds": list(candidate_ids),
                    "n": n,
                    "nReason": n_reason,
                    "expiresAt": expires_at,
                }
            ),
        )

    @staticmethod
    def pick_received_event(
        candidate_id: str, auto: bool, chips: list[dict[str, str]] | None = None
    ) -> ProgressEvent:
        chip_items = [{"candidateId": c["candidateId"], "chip": c["chip"]} for c in chips or []]
        return ProgressEvent(
            "pick.received",
            _clean({"candidateId": candidate_id, "auto": auto, "chips": chip_items or None}),
        )

    @staticmethod
    def finding_event(
        candidate_id: str, stage: str, loop: int, finding: Any, channel_id: str | None = None
    ) -> ProgressEvent:
        data = finding.model_dump(exclude_none=True) if hasattr(finding, "model_dump") else finding
        return ProgressEvent(
            "guardian.finding",
            _clean(
                {
                    "candidateId": candidate_id,
                    "stage": stage,
                    "loop": loop,
                    "ruleId": data["ruleId"],
                    "severity": data["severity"],
                    "fix": data["fix"],
                    "targetAgent": data.get("targetAgent"),
                    "messageKey": data["messageKey"],
                    "params": safe_params(data.get("params")),
                    "region": data.get("region"),
                    "evidenceRef": _ref(data.get("evidenceRef")),
                    "verified": data.get("verified"),
                    # 007 additive fields (no fix hints or free text)
                    "gate": data.get("gate"),
                    "method": data.get("method"),
                    "status": data.get("status"),
                    "needsReview": data.get("needsReview"),
                    "channelId": channel_id,
                }
            ),
        )

    @staticmethod
    def verdict_event(
        candidate_id: str, stage: str, loop: int, verdict: Any, route: str | None = None
    ) -> ProgressEvent:
        data = verdict.model_dump(exclude_none=True) if hasattr(verdict, "model_dump") else verdict
        return ProgressEvent(
            "guardian.verdict",
            _clean(
                {
                    "candidateId": candidate_id,
                    "stage": stage,
                    "loop": loop,
                    "verdict": data["verdict"],
                    "score": data.get("score"),
                    "slopScore": data.get("slopScore"),
                    "judge": data["judge"],
                    "borderline": data.get("borderline"),
                    "counts": counts(data.get("findings") or []),
                    "route": route,
                    # 007 additive fields
                    "hardGateFailures": [
                        g["gateId"]
                        for g in data.get("hardGates") or []
                        if g.get("result") == "fail"
                    ][:30]
                    or None,
                    "calibrationStatus": (data.get("calibration") or {}).get("status"),
                    "channelId": data.get("channelId"),
                    "attempt": data.get("attempt"),
                    "escalated": _escalated(data),
                }
            ),
        )

    @staticmethod
    def loop_iteration_event(
        loop: int, cap: int, reason: str, rule_ids: list[str] | None = None
    ) -> ProgressEvent:
        return ProgressEvent(
            "loop.iteration",
            _clean(
                {
                    "loop": loop,
                    "cap": cap,
                    "reason": reason,
                    "ruleIds": list(dict.fromkeys(rule_ids or []))[:20] or None,
                }
            ),
        )

    @staticmethod
    def copy_ready_event(
        copy_id: str,
        languages: list[str],
        register: str,
        flagged: bool,
        rewrites: int | None = None,
        disclaimers: int | None = None,
    ) -> ProgressEvent:
        return ProgressEvent(
            "copy.ready",
            _clean(
                {
                    "copyId": copy_id,
                    "languages": list(languages),
                    "register": register,
                    "flagged": flagged,
                    "rewrites": rewrites,
                    "disclaimers": disclaimers,
                }
            ),
        )

    @staticmethod
    def g3_blocked_event(category: str | None = None) -> ProgressEvent:
        return ProgressEvent(
            "guardrail.blocked",
            _clean({"stage": "G3", "reasonCode": "indirect_attack_dropped", "category": category}),
        )

    # Direct emitters ---------------------------------------------------------------------------

    async def agent_step(self, agent: str, status: str, **kwargs: Any) -> None:
        await self.send(self.agent_step_event(agent, status, **kwargs))

    async def progress(self, step: str, **kwargs: Any) -> None:
        await self.send(self.progress_event(step, **kwargs))

    async def candidate_ready(self, **kwargs: Any) -> None:
        await self.send(self.candidate_ready_event(**kwargs))

    async def pick_requested(self, *args: Any, **kwargs: Any) -> None:
        await self.send(self.pick_requested_event(*args, **kwargs))

    async def pick_received(self, *args: Any, **kwargs: Any) -> None:
        await self.send(self.pick_received_event(*args, **kwargs))

    async def finding(self, *args: Any, **kwargs: Any) -> None:
        await self.send(self.finding_event(*args, **kwargs))

    async def verdict(self, *args: Any, **kwargs: Any) -> None:
        await self.send(self.verdict_event(*args, **kwargs))

    async def loop_iteration(self, *args: Any, **kwargs: Any) -> None:
        await self.send(self.loop_iteration_event(*args, **kwargs))

    async def copy_ready(self, *args: Any, **kwargs: Any) -> None:
        await self.send(self.copy_ready_event(*args, **kwargs))

    async def g3_blocked(self, category: str | None = None) -> None:
        await self.send(self.g3_blocked_event(category))
