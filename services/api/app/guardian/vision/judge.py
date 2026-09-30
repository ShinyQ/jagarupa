"""Vision judges (T033, T042, T043, FR-021 to FR-031).

First pass on `GUARDIAN_FIRST_PASS_DEPLOYMENT` (`chat`, Luna at CHAT_REASONING_EFFORT); final
judge on `vision-judge` (Sol at JUDGE_REASONING_EFFORT) only when escalated. Both reuse the 006
`StructuredAgent` (one repair turn on invalid output, one fallback on `chat-fallback` for errors,
throttling or the 60 s timeout). When both fail the call returns status `failed` and the engine
adds `GRD-JUDGE-01` (verdict at most `refine`). Usage of every call goes to the usage ledger.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from app.campaign.agents import AgentFailed, AgentResult, StructuredAgent, text_usage_entry
from app.campaign.models import JudgeInfo
from app.guardian.models import VisionJudgment
from app.guardian.vision.prompts import JudgeRequest, build_messages
from app.guardian.vision.schema import Sanitized, sanitize

if TYPE_CHECKING:
    from app.campaign.agents import StructuredChat
    from app.core.config import Settings

MODELS = {"chat": "gpt-6-luna", "vision-judge": "gpt-6-sol", "chat-fallback": "gpt-6-sol"}


@dataclass
class JudgeCall:
    role: str
    info: JudgeInfo
    result: Sanitized | None
    usage: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] | None = None

    @property
    def ok(self) -> bool:
        return self.result is not None


class VisionJudges:
    def __init__(self, chat: StructuredChat, settings: Settings, timeout: float = 60.0) -> None:
        self.first = StructuredAgent(
            chat,
            deployment=settings.guardian_first_pass_deployment,
            effort=settings.chat_reasoning_effort,
            fallback_deployment=settings.aoai_deployment_chat_fallback,
            fallback_effort=settings.fallback_reasoning_effort,
            timeout=timeout,
        )
        self.final = StructuredAgent(
            chat,
            deployment=settings.aoai_deployment_vision_judge,
            effort=settings.judge_reasoning_effort,
            fallback_deployment=settings.aoai_deployment_chat_fallback,
            fallback_effort=settings.fallback_reasoning_effort,
            timeout=timeout,
        )

    async def judge(self, req: JudgeRequest, *, final: bool, run_id: str, user: str) -> JudgeCall:
        role = "final" if final else "first_pass"
        agent = self.final if final else self.first
        primary = "vision-judge" if final else "chat"
        system, content = build_messages(req, final)
        started = time.monotonic()
        try:
            result = await agent.run(
                f"guardian_{role}", system, content, VisionJudgment, run_id=run_id, user=user
            )
        except AgentFailed as failed:
            entry = text_usage_entry(run_id, f"guardian_{role}", failed)
            entry["deployment"] = primary
            entry["model"] = MODELS[primary]
            return JudgeCall(
                role,
                JudgeInfo(
                    role=role,
                    status="failed",
                    latencyMs=int((time.monotonic() - started) * 1000),
                ),
                None,
                [entry],
            )
        return self._done(role, primary, req, result, run_id)

    @staticmethod
    def _done(
        role: str, primary: str, req: JudgeRequest, result: AgentResult, run_id: str
    ) -> JudgeCall:
        deployment = "chat-fallback" if result.degraded else primary
        entry = text_usage_entry(run_id, f"guardian_{role}", result)
        entry["deployment"] = deployment
        entry["model"] = MODELS[deployment]
        calls = int(result.usage.get("calls", 1) or 1)
        status = "fallback" if result.degraded else ("repaired" if calls > 1 else "ok")
        effort = result.effort if result.effort in ("xhigh", "high") else None
        judgment = result.data
        assert isinstance(judgment, VisionJudgment)
        return JudgeCall(
            role,
            JudgeInfo(
                role=role,
                status=status,
                deployment=deployment,
                model=MODELS[deployment],
                effort=effort,
                latencyMs=result.duration_ms,
            ),
            sanitize(judgment, req.allowed, req.criterion_keys, req.code_decided),
            [entry],
            judgment.model_dump(mode="json"),
        )
