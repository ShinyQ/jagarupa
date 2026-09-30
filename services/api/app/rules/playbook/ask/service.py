""" "Tanya aturan" ask service (T069, T075, FR-077 to FR-087).

`admit` runs before the stream starts and raises the frozen errors: question outside 1 to 1,000
characters or refused by the G1 input gate -> `ASK_INPUT_BLOCKED` (422); more than 10 questions
per user per minute or 200 per tenant per hour -> `ASK_RATE_LIMITED` (429); neither the agent nor
the knowledge base configured -> `ASK_UNAVAILABLE` (503).

`stream` yields `playbook-ask-event.v1` payloads:
- agent mode: `jr-playbook-agent` through the Foundry project OpenAI client (Responses streaming,
  agent reference, `store=False`, no conversation object). `knowledge_base_retrieve` tool results
  are parsed into citations after G3 screening; every `mcp_approval_request` is answered by
  `approvals.decide` (deny by default, `jagarupa_campaigns` always refused) before any tool runs,
  and never forwarded to the browser,
- direct mode when the agent fails before its first token: one retrieve at effort `low`
  (`ga_minimal` fallback), G3 screening, then a `chat` completion or the deterministic
  extractive answer,
- a 90 s cap (`ASK_TIMEOUT`, retryable), `answer_uncited` when no citation was used.
Nothing is stored: no question or answer text in events beyond the answer deltas, logs, spans,
usage entries or Cosmos. Usage is one `playbook_usage` entry with 0 credits.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterator, Callable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from app.core.errors import JrError
from app.core.ids import iso, ulid
from app.guardrails.input_gate import GateInput, InputGate, run_gate
from app.rules.playbook import telemetry
from app.rules.playbook.ask.approvals import PLAYBOOK_SERVER_LABEL, decide
from app.rules.playbook.ask.direct import DirectComposer, extractive_answer
from app.rules.playbook.ask.limits import AskRateLimiter
from app.rules.playbook.ask.stream_map import AskStream
from app.rules.playbook.citations import parse_tool_output
from app.rules.playbook.models import PlaybookUnavailable
from app.rules.playbook.screening import screen_passages

if TYPE_CHECKING:
    from app.rules.playbook.retriever import PlaybookRetriever

logger = logging.getLogger(__name__)

MAX_QUESTION = 1000
MAX_HISTORY_CHARS = 12_000
MAX_AGENT_ROUNDS = 3
FIRST_EVENT_TIMEOUT = 30.0
ASK_RUN_KIND = "playbook_ask"
KB_TOOL = "knowledge_base_retrieve"


class HistoryTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    text: str = Field(min_length=1, max_length=4000)


class PlaybookAskRequest(BaseModel):
    """playbook-ask-request.v1 (question length is checked by the service so that a violation
    returns `ASK_INPUT_BLOCKED` rather than a generic validation error)."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(max_length=4000)
    history: list[HistoryTurn] = Field(default_factory=list, max_length=6)
    locale: Literal["id", "en"] = "id"
    ruleId: str | None = Field(default=None, pattern=r"^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$")


class PlaybookAgentClient(Protocol):
    model: str

    def stream(self, items: list[dict[str, Any]]) -> AsyncIterator[Mapping[str, Any]]:
        """Responses stream events of the agent as plain dicts (`type` plus payload)."""


class FoundryPlaybookAgent:
    """`jr-playbook-agent` via `AIProjectClient.get_openai_client()` (keyless). The agent is
    referenced by name; `store=False` keeps no response or conversation state in the service
    (approval continuations resend the previous output items)."""

    def __init__(self, openai_client: Any, agent_name: str, model: str = "chat") -> None:
        self.client = openai_client
        self.agent_name = agent_name
        self.model = model

    async def stream(self, items: list[dict[str, Any]]) -> AsyncIterator[Mapping[str, Any]]:
        response = await self.client.responses.create(
            input=items,
            stream=True,
            store=False,
            extra_body={"agent_reference": {"name": self.agent_name, "type": "agent_reference"}},
        )
        async for event in response:
            dump = getattr(event, "model_dump", None)
            yield dump(mode="json") if callable(dump) else dict(event)


@dataclass
class AskPlan:
    ask_id: str
    question: str
    history: list[dict[str, str]]
    locale: str
    rule_id: str | None
    history_truncated: bool = False
    started: float = 0.0

    def agent_input(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = [
            {"role": turn["role"], "content": turn["text"]} for turn in self.history
        ]
        context = f"(Konteks aturan: {self.rule_id})\n" if self.rule_id else ""
        items.append({"role": "user", "content": context + self.question})
        return items


class _AgentUnavailable(Exception):
    def __init__(self, reason: str, *, after_text: bool = False) -> None:
        super().__init__(reason)
        self.reason = reason
        self.after_text = after_text


@dataclass
class _AgentState:
    model: str
    usage: dict[str, int] = field(default_factory=dict)
    first: bool = True


def _model_label(raw: Any, default: str) -> str:
    text = str(raw or "").lower()
    if "kb-model" in text or "gpt-5.6" in text:
        return "kb-model"
    if text.startswith("chat") or "gpt-6" in text:
        return "chat"
    return default


def _item(event: Mapping[str, Any]) -> Mapping[str, Any]:
    item = event.get("item")
    return item if isinstance(item, Mapping) else {}


class AskService:
    def __init__(
        self,
        *,
        retriever: PlaybookRetriever | None,
        gate: InputGate,
        usage: Any = None,
        agent: PlaybookAgentClient | None = None,
        composer: DirectComposer | None = None,
        limiter: AskRateLimiter | None = None,
        timeout: float = 90.0,
        gate_timeout: float = 5.0,
        first_event_timeout: float = FIRST_EVENT_TIMEOUT,
        server_label: str = PLAYBOOK_SERVER_LABEL,
        knowledge_base: str = "kb-umkm-playbook",
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.retriever = retriever
        self.gate = gate
        self.usage = usage
        self.agent = agent
        self.composer = composer
        self.limiter = limiter or AskRateLimiter()
        self.timeout = timeout
        self.gate_timeout = gate_timeout
        self.first_event_timeout = first_event_timeout
        self.server_label = server_label
        self.knowledge_base = knowledge_base
        self.clock = clock

    # Admission --------------------------------------------------------------------------

    async def admit(self, ctx: Any, request: PlaybookAskRequest) -> AskPlan:
        question = request.question
        if not question.strip() or len(question) > MAX_QUESTION:
            raise JrError("ASK_INPUT_BLOCKED")
        if self.agent is None and self.retriever is None:
            raise JrError("ASK_UNAVAILABLE")
        wait = self.limiter.acquire(ctx.tenant_id, ctx.user_id)
        if wait is not None:
            logger.info("playbook ask rate limited")
            raise JrError("ASK_RATE_LIMITED", details={"retryAfterSeconds": wait})
        decision = await run_gate(
            self.gate,
            GateInput(
                tenant_id=ctx.tenant_id,
                user_id=ctx.user_id,
                run_kind=ASK_RUN_KIND,
                text_fields={"question": question},
                locale=request.locale,
            ),
            self.gate_timeout,
        )
        if not decision.allow:
            logger.info("playbook ask refused by G1: %s", decision.reason_code)
            raise JrError("ASK_INPUT_BLOCKED")
        history = [turn.model_dump() for turn in request.history]
        truncated = False
        while history and sum(len(t["text"]) for t in history) > MAX_HISTORY_CHARS:
            history.pop(0)
            truncated = True
        return AskPlan(
            ask_id=f"ask-{ulid()}",
            question=question,
            history=history,
            locale=request.locale,
            rule_id=request.ruleId,
            history_truncated=truncated,
            started=self.clock(),
        )

    # Stream -----------------------------------------------------------------------------

    async def stream(self, ctx: Any, plan: AskPlan) -> AsyncIterator[dict[str, Any]]:
        s = AskStream(plan.ask_id)
        meta: dict[str, Any] = {"mode": None, "model": None, "outcome": "completed"}
        inner = self._run(ctx, plan, s, meta)
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.timeout
        try:
            while True:
                remaining = deadline - loop.time()
                try:
                    if remaining <= 0:
                        raise TimeoutError
                    event = await asyncio.wait_for(inner.__anext__(), remaining)
                except StopAsyncIteration:
                    break
                except TimeoutError:
                    meta["outcome"] = "timeout"
                    for extra in s.flush():
                        yield extra
                    yield s.error("ASK_TIMEOUT", True)
                    break
                if event["type"] == "ask.error":
                    meta["outcome"] = "error"
                yield event
        finally:
            await inner.aclose()
            await self._record(ctx, plan, s, meta)

    async def _record(self, ctx: Any, plan: AskPlan, s: AskStream, meta: dict[str, Any]) -> None:
        latency = int((self.clock() - plan.started) * 1000)
        with telemetry.span(
            "ask",
            tenant=ctx.tenant_id,
            knowledge_base=self.knowledge_base,
            mode=meta["mode"],
            model=meta["model"],
            question_length=len(plan.question),
            language=plan.locale,
            citations=len(s.cited),
            tool_calls=s.tool_calls,
            tool_refused=s.tool_refused,
            notices=",".join(s.notices) or None,
            outcome=meta["outcome"],
        ) as current:
            telemetry.set_attrs(current, latency_ms=latency)
        if self.usage is None:
            return
        usage = meta.get("usage") or {}
        try:
            await self.usage.add(
                ctx,
                {
                    "id": f"pu-{ulid()}",
                    "type": "playbook_usage",
                    "operation": "ask",
                    "askId": plan.ask_id,
                    "mode": meta["mode"],
                    "deployment": meta["model"],
                    "knowledgeBase": self.knowledge_base,
                    "inputTokens": int(usage.get("input_tokens") or 0),
                    "outputTokens": int(usage.get("output_tokens") or 0),
                    "citations": len(s.cited),
                    "toolRefused": s.tool_refused,
                    "outcome": meta["outcome"],
                    "latencyMs": latency,
                    "credits": 0,
                    "createdAt": iso(),
                },
            )
        except Exception as exc:  # noqa: BLE001 - usage never breaks the answer
            logger.warning("playbook ask usage write failed: %s", type(exc).__name__)

    async def _run(
        self, ctx: Any, plan: AskPlan, s: AskStream, meta: dict[str, Any]
    ) -> AsyncIterator[dict[str, Any]]:
        if self.agent is not None:
            try:
                async for event in self._agent(ctx, plan, s, meta):
                    yield event
                return
            except _AgentUnavailable as exc:
                logger.warning("playbook agent unavailable: %s", exc.reason)
                if exc.after_text:
                    for extra in s.flush():
                        yield extra
                    yield s.error("ASK_UNAVAILABLE", True)
                    return
        async for event in self._direct(ctx, plan, s, meta):
            yield event

    async def _agent(
        self, ctx: Any, plan: AskPlan, s: AskStream, meta: dict[str, Any]
    ) -> AsyncIterator[dict[str, Any]]:
        assert self.agent is not None
        state = _AgentState(model=self.agent.model)
        items = plan.agent_input()
        version = await self.retriever.playbook_version() if self.retriever else None
        for _ in range(MAX_AGENT_ROUNDS):
            responses: list[dict[str, Any]] = []
            outputs: list[dict[str, Any]] = []
            events = self.agent.stream(items)
            try:
                while True:
                    try:
                        if state.first:
                            event = await asyncio.wait_for(
                                events.__anext__(), self.first_event_timeout
                            )
                        else:
                            event = await events.__anext__()
                    except StopAsyncIteration:
                        break
                    except _AgentUnavailable:
                        raise
                    except Exception as exc:  # noqa: BLE001 - classified by position
                        raise _AgentUnavailable(type(exc).__name__, after_text=s.has_text) from exc
                    kind = str(event.get("type") or "")
                    if kind in {"response.failed", "error", "response.incomplete"}:
                        raise _AgentUnavailable(kind, after_text=s.has_text)
                    if state.first:
                        state.first = False
                        model = _model_label(
                            (event.get("response") or {}).get("model"), state.model
                        )
                        state.model = model
                        meta.update(mode="agent", model=model)
                        yield s.started("agent", model)
                        if plan.history_truncated:
                            notice = s.notice("history_truncated")
                            if notice:
                                yield notice
                    for out in await self._agent_event(ctx, event, s, state, version):
                        yield out
                    if kind == "response.output_item.done":
                        item = dict(_item(event))
                        if item:
                            outputs.append(item)
                        if item.get("type") == "mcp_approval_request":
                            decision = decide(item, server_label=self.server_label)
                            logger.info(
                                "playbook tool approval %s: %s",
                                "granted" if decision.approve else "refused",
                                decision.tool or "unknown",
                            )
                            response = decision.response_item()
                            if response is not None:
                                responses.append(response)
                            if not decision.approve:
                                yield s.tool(decision.event_tool, "refused")
                                notice = s.notice("tool_refused")
                                if notice:
                                    yield notice
            finally:
                closer = getattr(events, "aclose", None)
                if closer is not None:
                    await closer()
            if not responses:
                break
            items = [*items, *outputs, *responses]
        if state.first:
            raise _AgentUnavailable("empty_stream")
        meta["usage"] = state.usage
        for out in s.completed("agent", state.model, int((self.clock() - plan.started) * 1000)):
            yield out

    async def _agent_event(
        self,
        ctx: Any,
        event: Mapping[str, Any],
        s: AskStream,
        state: _AgentState,
        version: str | None,
    ) -> list[dict[str, Any]]:
        kind = str(event.get("type") or "")
        if kind == "response.output_text.delta":
            return s.text(str(event.get("delta") or ""))
        if kind == "response.completed":
            response = event.get("response") or {}
            usage = response.get("usage") or {}
            state.usage = {
                "input_tokens": int(usage.get("input_tokens") or 0),
                "output_tokens": int(usage.get("output_tokens") or 0),
            }
            return []
        item = _item(event)
        if item.get("type") != "mcp_call" or item.get("name") != KB_TOOL:
            # Other tools never surface: approval requests are handled by the caller and no
            # arguments or outputs of any other tool reach the browser.
            return []
        if kind == "response.output_item.added":
            return [s.tool(KB_TOOL, "started")]
        if kind != "response.output_item.done":
            return []
        if item.get("error"):
            return [s.tool(KB_TOOL, "failed")]
        out = [s.tool(KB_TOOL, "completed")]
        passages = parse_tool_output(item.get("output"))
        if not passages or self.retriever is None or version is None:
            return out
        kept, dropped = await screen_passages(self.retriever.guard, ctx, passages)
        dropped_refs = {p.ref_id for p in passages} - {p.ref_id for p in kept}
        s.forget(dropped_refs)
        s.register([p.citation(version) for p in kept])
        if dropped:
            notice = s.notice("source_ignored_for_safety")
            if notice:
                out.append(notice)
        return out

    async def _direct(
        self, ctx: Any, plan: AskPlan, s: AskStream, meta: dict[str, Any]
    ) -> AsyncIterator[dict[str, Any]]:
        composer = self.composer
        model = composer.model if composer is not None else None
        meta.update(mode="direct", model=model)
        if s.seq == 0:
            yield s.started("direct", model)
            if plan.history_truncated:
                notice = s.notice("history_truncated")
                if notice:
                    yield notice
        notice = s.notice("direct_mode")
        if notice:
            yield notice
        if self.retriever is None:
            yield s.error("ASK_UNAVAILABLE", True)
            meta["outcome"] = "error"
            return
        try:
            result = await self.retriever.retrieve_detailed(plan.question, "low", ctx=ctx)
        except PlaybookUnavailable as exc:
            logger.warning("playbook direct retrieval unavailable: %s", exc.reason)
            yield s.error("ASK_UNAVAILABLE", True)
            return
        if result.mode == "ga_minimal":
            notice = s.notice("ga_minimal")
            if notice:
                yield notice
        if result.dropped:
            notice = s.notice("source_ignored_for_safety")
            if notice:
                yield notice
        s.register(result.citations)
        answered = False
        if composer is not None and result.citations:
            try:
                async for chunk in composer.stream(
                    plan.question, plan.history, plan.locale, result.citations
                ):
                    answered = answered or bool(chunk)
                    for event in s.text(chunk):
                        yield event
            except Exception as exc:  # noqa: BLE001 - deterministic answer below
                logger.warning("playbook direct completion failed: %s", type(exc).__name__)
                if answered:
                    for extra in s.flush():
                        yield extra
                    yield s.error("ASK_UNAVAILABLE", True)
                    return
        if not answered:
            model = None
            meta["model"] = None
            for event in s.text(extractive_answer(plan.locale, result.citations, plan.rule_id)):
                yield event
        for event in s.completed("direct", model, int((self.clock() - plan.started) * 1000)):
            yield event
