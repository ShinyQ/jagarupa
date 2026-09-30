"""Model calls of the kit run (research R5): exactly two logical calls per run on `chat`
(`gpt-6-luna`, `CHAT_REASONING_EFFORT`, never `max`), strict structured output, one repair retry on
invalid output, fallback to `chat-fallback` (`gpt-6-sol`, at most `high`) on 429, 5xx, timeout or
unusable output. Keyless (Entra token provider). No image generation model is ever called."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.brand import schemas

logger = logging.getLogger(__name__)

DEPLOYMENT_MODELS = {"chat": "gpt-6-luna", "chat-fallback": "gpt-6-sol"}
FIRST_ATTEMPT_TIMEOUT = 60.0
MAX_COMPLETION_TOKENS = 16000


@dataclass
class Usage:
    calls: int = 0
    fallbackCalls: int = 0
    inputTokens: int = 0
    outputTokens: int = 0
    reasoningTokens: int = 0

    def add(self, other: Usage) -> None:
        for name in vars(self):
            setattr(self, name, getattr(self, name) + getattr(other, name))


@dataclass
class ModelResult:
    data: dict[str, Any]
    deployment: str
    model: str
    effort: str
    fallback_used: bool
    usage: Usage = field(default_factory=Usage)

    def meta(self) -> dict[str, Any]:
        return {
            "deployment": self.deployment,
            "model": self.model,
            "effort": self.effort,
            "fallbackUsed": self.fallback_used,
        }


class ModelFailed(Exception):
    def __init__(self, usage: Usage) -> None:
        super().__init__("structured model call failed after repair and fallback")
        self.usage = usage


class BrandModel(Protocol):
    async def structured(
        self,
        schema_name: str,
        system: str,
        content: list[dict[str, Any]],
        *,
        user: str,
        validate: Callable[[dict[str, Any]], dict[str, Any]],
    ) -> ModelResult: ...


def image_part(jpeg: bytes, detail: str = "low") -> dict[str, Any]:
    url = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")
    return {"type": "image_url", "image_url": {"url": url, "detail": detail}}


def png_part(png: bytes, detail: str = "high") -> dict[str, Any]:
    url = "data:image/png;base64," + base64.b64encode(png).decode("ascii")
    return {"type": "image_url", "image_url": {"url": url, "detail": detail}}


def text_part(text: str) -> dict[str, Any]:
    return {"type": "text", "text": text}


def checker(schema_name: str, coerce: Callable[[dict[str, Any]], dict[str, Any]] | None = None):
    def validate(data: dict[str, Any]) -> dict[str, Any]:
        value = coerce(data) if coerce else data
        schemas.check(schema_name, value)
        return value

    return validate


def _retryable(exc: BaseException) -> bool:
    try:
        import openai
    except ImportError:  # pragma: no cover
        return isinstance(exc, asyncio.TimeoutError)
    if isinstance(exc, openai.RateLimitError | openai.APITimeoutError | openai.APIConnectionError):
        return True
    if isinstance(exc, openai.APIStatusError):
        return exc.status_code == 429 or exc.status_code >= 500
    return isinstance(exc, asyncio.TimeoutError | TimeoutError)


class _Invalid(Exception):
    def __init__(self, raw: str, message: str) -> None:
        super().__init__(message)
        self.raw = raw


class AoaiBrandModel:
    def __init__(
        self,
        client: Any,
        *,
        deployment: str,
        effort: str,
        fallback_deployment: str,
        fallback_effort: str,
        timeout: float = FIRST_ATTEMPT_TIMEOUT,
    ) -> None:
        self._client = client
        self._plan = [(deployment, effort, False), (fallback_deployment, fallback_effort, True)]
        self._timeout = timeout

    async def _once(
        self,
        deployment: str,
        effort: str,
        schema_name: str,
        messages: list[dict[str, Any]],
        user: str,
        validate: Callable[[dict[str, Any]], dict[str, Any]],
        usage: Usage,
    ) -> dict[str, Any]:
        from app.library.ai.limits import model_slot

        async with model_slot():
            response = await asyncio.wait_for(
                self._client.chat.completions.create(
                    model=deployment,
                    messages=messages,
                    reasoning_effort=effort,
                    max_completion_tokens=MAX_COMPLETION_TOKENS,
                    response_format=schemas.response_format(schema_name),
                    user=user,
                ),
                timeout=self._timeout,
            )
        raw_usage = getattr(response, "usage", None)
        details = getattr(raw_usage, "completion_tokens_details", None) if raw_usage else None
        usage.calls += 1
        usage.inputTokens += int(getattr(raw_usage, "prompt_tokens", 0) or 0)
        usage.outputTokens += int(getattr(raw_usage, "completion_tokens", 0) or 0)
        usage.reasoningTokens += int(getattr(details, "reasoning_tokens", 0) or 0) if details else 0
        content = response.choices[0].message.content or ""
        try:
            return validate(json.loads(content))
        except (ValueError, schemas.SchemaError) as exc:
            raise _Invalid(content, str(exc)[:1500]) from exc

    async def structured(
        self,
        schema_name: str,
        system: str,
        content: list[dict[str, Any]],
        *,
        user: str,
        validate: Callable[[dict[str, Any]], dict[str, Any]],
    ) -> ModelResult:
        usage = Usage()
        base = [{"role": "system", "content": system}, {"role": "user", "content": content}]
        for deployment, effort, is_fallback in self._plan:
            if is_fallback:
                usage.fallbackCalls += 1
            messages = list(base)
            for attempt in range(2):
                try:
                    data = await self._once(
                        deployment, effort, schema_name, messages, user, validate, usage
                    )
                    return ModelResult(
                        data=data,
                        deployment=deployment,
                        model=DEPLOYMENT_MODELS.get(deployment, deployment),
                        effort=effort,
                        fallback_used=is_fallback,
                        usage=usage,
                    )
                except _Invalid as exc:
                    logger.warning(
                        "%s invalid output on %s (attempt %d)", schema_name, deployment, attempt + 1
                    )
                    messages = base + [
                        {"role": "assistant", "content": exc.raw[:8000]},
                        {
                            "role": "user",
                            "content": "The JSON above does not match the schema: "
                            + str(exc)
                            + ". Return corrected JSON only.",
                        },
                    ]
                except Exception as exc:  # noqa: BLE001 - transport errors move to the fallback
                    if not _retryable(exc):
                        logger.exception("%s call failed on %s", schema_name, deployment)
                    else:
                        logger.warning(
                            "%s transient failure on %s: %s",
                            schema_name,
                            deployment,
                            type(exc).__name__,
                        )
                    break
        raise ModelFailed(usage)


def build_brand_model(settings: Any) -> AoaiBrandModel:
    from azure.identity.aio import DefaultAzureCredential, get_bearer_token_provider
    from openai import AsyncAzureOpenAI

    from app.library.ai import COGNITIVE_SCOPE

    if not settings.azure_openai_endpoint:
        raise RuntimeError("AZURE_OPENAI_ENDPOINT is not configured")
    client = AsyncAzureOpenAI(
        azure_endpoint=settings.azure_openai_endpoint,
        api_version=settings.azure_openai_api_version,
        azure_ad_token_provider=get_bearer_token_provider(
            DefaultAzureCredential(), COGNITIVE_SCOPE
        ),
        max_retries=0,
        timeout=180.0,
    )
    return AoaiBrandModel(
        client,
        deployment=settings.aoai_deployment_chat,
        effort=settings.chat_reasoning_effort,
        fallback_deployment=settings.aoai_deployment_chat_fallback,
        fallback_effort=settings.fallback_reasoning_effort,
    )
