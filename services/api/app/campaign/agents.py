"""Campaign agents (T014, research R10, FR-018, FR-019, FR-025, FR-052, FR-066, FR-071).

`StructuredAgent.run` calls `chat` (`gpt-6-luna`, `CHAT_REASONING_EFFORT`) through the Agent
Framework `FoundryChatClient` with strict structured output (`response_format` = pydantic model),
gives invalid output one repair turn with the validation error, and falls back once to
`chat-fallback` (`gpt-6-sol`, `FALLBACK_REASONING_EFFORT`, at most `high`) on 429, 5xx, timeout
(60 s) or output still invalid after repair. `degraded` is set when the fallback served. The
transport is the `StructuredChat` protocol, so tests inject fakes (no runtime mock mode).
`check_model_policy` is the startup guard: Sol above `high`, any `max` effort or any Astra
deployment raises `MODEL_POLICY_VIOLATION`.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal, Protocol

from pydantic import BaseModel, ValidationError

from app.core.config import CHAT_EFFORTS, FORBIDDEN_MODEL, SOL_EFFORTS
from app.core.errors import JrError
from app.core.ids import iso, ulid

if TYPE_CHECKING:
    from app.core.config import Settings

logger = logging.getLogger(__name__)

Deployment = Literal["chat", "chat-fallback"]
DEPLOYMENT_MODELS = {"chat": "gpt-6-luna", "chat-fallback": "gpt-6-sol"}
DEFAULT_TIMEOUT = 60.0
TEXT_USAGE_TYPE = "text_usage"
# USD per 1M tokens (input, output incl. reasoning); estimates for the usage ledger only.
TOKEN_PRICES_USD = {"chat": (1.25, 10.0), "chat-fallback": (1.25, 10.0)}
ROLES = ("brief", "art_director", "copywriter")
# FR-049: tools each agent may call (G3 function middleware refuses everything else). No tool is
# registered in 006, so every allowlist is empty and any tool call is refused.
AGENT_TOOL_ALLOWLISTS: dict[str, frozenset[str]] = {
    "brief": frozenset(),
    "art_director": frozenset(),
    "copywriter": frozenset(),
}


def tool_allowlist(role: str) -> set[str]:
    return set(AGENT_TOOL_ALLOWLISTS.get(role, frozenset()))


@dataclass
class ChatUsage:
    calls: int = 0
    inputTokens: int = 0
    outputTokens: int = 0
    reasoningTokens: int = 0

    def as_dict(self) -> dict[str, int]:
        return dict(vars(self))


@dataclass
class ChatReply:
    text: str
    usage: ChatUsage = field(default_factory=ChatUsage)


@dataclass
class AgentResult:
    data: BaseModel
    deployment: Deployment
    effort: str
    degraded: bool
    usage: dict[str, int]
    duration_ms: int


class AgentFailed(Exception):
    """Final failure after repair and fallback; carries usage for the ledger."""

    def __init__(self, role: str, usage: ChatUsage, reason: str = "invalid_output") -> None:
        super().__init__(f"{role} agent failed: {reason}")
        self.role = role
        self.usage = usage
        self.reason = reason


class StructuredChat(Protocol):
    async def complete(
        self,
        deployment: str,
        effort: str,
        messages: list[dict[str, Any]],
        output: type[BaseModel],
        *,
        user: str,
        middleware: list[Any] | None = None,
    ) -> ChatReply:
        """One model call; `middleware` are Agent Framework function middleware (G3).
        `messages` items are `{role, content}` where content is text or a list of parts
        `{"type": "text", "text"}` / `{"type": "image", "data", "mime"}`."""


class CampaignAgents(Protocol):
    async def run(
        self,
        role: str,
        system: str,
        user_content: list[dict[str, Any]] | str,
        output: type[BaseModel],
        *,
        run_id: str,
        user: str,
        middleware: list[Any] | None = None,
    ) -> AgentResult: ...


def text_part(text: str) -> dict[str, Any]:
    return {"type": "text", "text": text}


def image_part(data: bytes, mime: str = "image/jpeg") -> dict[str, Any]:
    return {"type": "image", "data": data, "mime": mime}


def retryable(exc: BaseException) -> bool:
    """429, 5xx, connection errors and timeouts (unwrapping Agent Framework exceptions)."""
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if isinstance(current, asyncio.TimeoutError | TimeoutError):
            return True
        try:
            import openai
        except ImportError:  # pragma: no cover
            openai = None  # type: ignore[assignment]
        if openai is not None:
            if isinstance(
                current, openai.RateLimitError | openai.APITimeoutError | openai.APIConnectionError
            ):
                return True
            if isinstance(current, openai.APIStatusError):
                return current.status_code == 429 or current.status_code >= 500
        status = getattr(current, "status_code", None)
        if isinstance(status, int) and (status == 429 or status >= 500):
            return True
        current = getattr(current, "inner_exception", None) or current.__cause__
    return False


class _Invalid(Exception):
    def __init__(self, raw: str, message: str) -> None:
        super().__init__(message)
        self.raw = raw


class StructuredAgent:
    def __init__(
        self,
        chat: StructuredChat,
        *,
        deployment: str = "chat",
        effort: str = "xhigh",
        fallback_deployment: str = "chat-fallback",
        fallback_effort: str = "high",
        timeout: float = DEFAULT_TIMEOUT,
        clock: Any = time.monotonic,
    ) -> None:
        self.chat = chat
        self._plan: list[tuple[Deployment, str, str, bool]] = [
            ("chat", deployment, effort, False),
            ("chat-fallback", fallback_deployment, fallback_effort, True),
        ]
        self.timeout = timeout
        self.clock = clock

    async def _once(
        self,
        deployment: str,
        effort: str,
        messages: list[dict[str, Any]],
        output: type[BaseModel],
        user: str,
        usage: ChatUsage,
        middleware: list[Any] | None = None,
    ) -> BaseModel:
        reply = await asyncio.wait_for(
            self.chat.complete(
                deployment, effort, messages, output, user=user, middleware=middleware
            ),
            timeout=self.timeout,
        )
        usage.calls += 1
        usage.inputTokens += reply.usage.inputTokens
        usage.outputTokens += reply.usage.outputTokens
        usage.reasoningTokens += reply.usage.reasoningTokens
        try:
            return output.model_validate_json(reply.text)
        except (ValidationError, ValueError) as exc:
            raise _Invalid(reply.text, str(exc)[:1500]) from exc

    async def run(
        self,
        role: str,
        system: str,
        user_content: list[dict[str, Any]] | str,
        output: type[BaseModel],
        *,
        run_id: str,
        user: str,
        middleware: list[Any] | None = None,
    ) -> AgentResult:
        del run_id  # correlation lives on the span; the model sees no run or tenant ids
        started = self.clock()
        usage = ChatUsage()
        content = [text_part(user_content)] if isinstance(user_content, str) else user_content
        base = [{"role": "system", "content": system}, {"role": "user", "content": content}]
        reason = "invalid_output"
        for label, deployment, effort, degraded in self._plan:
            messages = list(base)
            for attempt in range(2):
                try:
                    data = await self._once(
                        deployment, effort, messages, output, user, usage, middleware
                    )
                except _Invalid as exc:
                    logger.warning("%s invalid output on %s (attempt %d)", role, label, attempt + 1)
                    reason = "invalid_output"
                    messages = [
                        *base,
                        {"role": "assistant", "content": exc.raw[:8000]},
                        {
                            "role": "user",
                            "content": "The JSON above does not match the schema: "
                            + str(exc)
                            + ". Return corrected JSON only.",
                        },
                    ]
                    continue
                except Exception as exc:  # noqa: BLE001 - classified below
                    if not retryable(exc):
                        logger.warning("%s call failed on %s: %s", role, label, type(exc).__name__)
                        raise AgentFailed(role, usage, "call_failed") from exc
                    logger.warning(
                        "%s transient failure on %s: %s", role, label, type(exc).__name__
                    )
                    reason = "unavailable"
                    break
                return AgentResult(
                    data=data,
                    deployment=label,
                    effort=effort,
                    degraded=degraded,
                    usage=usage.as_dict(),
                    duration_ms=int((self.clock() - started) * 1000),
                )
        raise AgentFailed(role, usage, reason)


class FoundryStructuredChat:
    """`StructuredChat` over Agent Framework `FoundryChatClient` (keyless, one client per
    deployment, shared by concurrent runs on the api event loop). With `api_key` (JR_AUTH_MODE=keys
    only) each deployment gets an `OpenAIChatClient` on the account's Azure OpenAI v1 route
    (`base_url`) instead: the same Responses API, without the Entra-only project endpoint."""

    def __init__(
        self,
        project_endpoint: str,
        credential: Any = None,
        *,
        api_key: str | None = None,
        base_url: str = "",
    ) -> None:
        if api_key:
            if not base_url:
                raise RuntimeError("AZURE_OPENAI_ENDPOINT is not configured")
        elif not project_endpoint:
            raise RuntimeError("AZURE_AI_PROJECT_ENDPOINT is not configured")
        self._endpoint = project_endpoint
        self._credential = credential
        self._api_key = api_key
        self._base_url = base_url
        self._clients: dict[str, Any] = {}

    def _client(self, deployment: str) -> Any:
        client = self._clients.get(deployment)
        if client is None and self._api_key:
            from agent_framework_openai import OpenAIChatClient

            client = OpenAIChatClient(
                model=deployment,
                api_key=self._api_key,
                base_url=self._base_url,
                default_headers={"api-key": self._api_key},
            )
            self._clients[deployment] = client
        elif client is None:
            from agent_framework_foundry import FoundryChatClient

            from app.core.azure_auth import default_credential

            if self._credential is None:
                self._credential = default_credential()
            client = FoundryChatClient(
                project_endpoint=self._endpoint, model=deployment, credential=self._credential
            )
            self._clients[deployment] = client
        return client

    @staticmethod
    def _messages(messages: list[dict[str, Any]]) -> list[Any]:
        from agent_framework import Content, Message

        out = []
        for item in messages:
            content = item["content"]
            if isinstance(content, str):
                out.append(Message(item["role"], [content]))
                continue
            parts: list[Any] = []
            for part in content:
                if part["type"] == "text":
                    parts.append(Content.from_text(part["text"]))
                else:
                    parts.append(Content.from_data(part["data"], part.get("mime", "image/jpeg")))
            out.append(Message(item["role"], parts))
        return out

    async def complete(
        self,
        deployment: str,
        effort: str,
        messages: list[dict[str, Any]],
        output: type[BaseModel],
        *,
        user: str,
        middleware: list[Any] | None = None,
    ) -> ChatReply:
        del user  # pseudonymous user ids are not sent to the Responses API
        response = await self._client(deployment).get_response(
            self._messages(messages),
            options={"response_format": output, "reasoning": {"effort": effort}},
            client_kwargs={"middleware": list(middleware)} if middleware else None,
        )
        raw = response.usage_details or {}
        usage = ChatUsage(
            calls=1,
            inputTokens=int(raw.get("input_token_count") or 0),
            outputTokens=int(raw.get("output_token_count") or 0),
            reasoningTokens=int(raw.get("reasoning_output_token_count") or 0),
        )
        return ChatReply(text=response.text or "", usage=usage)

    async def close(self) -> None:
        for client in self._clients.values():
            closer = getattr(client, "close", None)
            if closer is not None:
                result = closer()
                if asyncio.iscoroutine(result):
                    await result
        if self._credential is not None and hasattr(self._credential, "close"):
            await self._credential.close()


def check_model_policy(settings: Settings) -> None:
    """Startup guard (FR-071): refuse Sol effort above `high`, any `max` effort and any Astra
    deployment for the campaign agents."""
    problems: list[str] = []
    chat_effort = settings.chat_reasoning_effort.lower()
    if chat_effort == "max" or chat_effort not in CHAT_EFFORTS:
        problems.append("CHAT_REASONING_EFFORT")
    for name in ("fallback_reasoning_effort", "judge_reasoning_effort"):
        if getattr(settings, name).lower() not in SOL_EFFORTS:
            problems.append(name.upper())
    for name in (
        "aoai_deployment_chat",
        "aoai_deployment_chat_fallback",
        "aoai_deployment_vision_judge",
    ):
        if FORBIDDEN_MODEL in (getattr(settings, name) or "").lower():
            problems.append(name.upper())
    if problems:
        raise JrError("MODEL_POLICY_VIOLATION", details={"settings": problems})


def build_agents(settings: Settings, chat: StructuredChat | None = None) -> StructuredAgent:
    check_model_policy(settings)
    if chat is None and settings.keys_mode:
        from app.core.azure_auth import cognitive_key

        chat = FoundryStructuredChat(
            settings.azure_ai_project_endpoint,
            api_key=cognitive_key(settings, "ai"),
            base_url=f"{settings.azure_openai_endpoint.rstrip('/')}/openai/v1/",
        )
    transport = chat or FoundryStructuredChat(settings.azure_ai_project_endpoint)
    return StructuredAgent(
        transport,
        deployment=settings.aoai_deployment_chat,
        effort=settings.chat_reasoning_effort,
        fallback_deployment=settings.aoai_deployment_chat_fallback,
        fallback_effort=settings.fallback_reasoning_effort,
        timeout=settings.campaign_agent_timeout_seconds,
    )


def text_usage_entry(run_id: str, role: str, result: AgentResult | AgentFailed) -> dict[str, Any]:
    """`text_usage` document for `usage_ledger` (data-model section 8); moves no credits."""
    if isinstance(result, AgentResult):
        deployment, effort, usage = result.deployment, result.effort, result.usage
    else:
        deployment, effort, usage = "chat", "", result.usage.as_dict()
    price_in, price_out = TOKEN_PRICES_USD.get(deployment, (0.0, 0.0))
    usd = (usage.get("inputTokens", 0) * price_in + usage.get("outputTokens", 0) * price_out) / 1e6
    return {
        "id": f"tu-{ulid()}",
        "type": TEXT_USAGE_TYPE,
        "runId": run_id,
        "role": role,
        "deployment": deployment,
        "model": DEPLOYMENT_MODELS.get(deployment, deployment),
        "effort": effort,
        "inputTokens": usage.get("inputTokens", 0),
        "outputTokens": usage.get("outputTokens", 0),
        "reasoningTokens": usage.get("reasoningTokens", 0),
        "usd": round(usd, 6),
        "createdAt": iso(),
    }
