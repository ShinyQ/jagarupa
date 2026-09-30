"""Structured image verbalization on `chat` with fallback to `chat-fallback` (research R6).

Keyless: `AsyncAzureOpenAI` with an Entra token provider. Strict JSON schema output from
`contracts/library/verbalization.v1.schema.json` (vendored copy used when the repo contracts are
not in the container); the response is coerced to the schema limits and validated before use.
"""

from __future__ import annotations

import asyncio
import base64
import copy
import io
import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

import jsonschema
from PIL import Image

from app.core.config import SERVICE_ROOT
from app.library.ai.limits import model_slot
from app.library.ai.prompts import SYSTEM_PROMPT, user_prompt
from app.library.models import IngestUsage
from app.library.ports import Verbalization

logger = logging.getLogger(__name__)

SCHEMA_NAME = "verbalization_v1"
CONTRACT_PATH = SERVICE_ROOT.parents[1] / "contracts" / "library" / "verbalization.v1.schema.json"
VENDORED_PATH = Path(__file__).with_name("verbalization.v1.schema.json")
MODEL_LONG_EDGE = 1536
RETRIES = 2
BACKOFF_SECONDS = (1.0, 3.0)
MAX_COMPLETION_TOKENS = 6000
# Deployment name -> model recorded on the asset for audit (docs/deployment/00-conventions.md).
DEPLOYMENT_MODELS = {"chat": "gpt-6-luna", "chat-fallback": "gpt-6-sol"}
# JSON schema keywords sent to the model (strict mode subset); limits are enforced in code.
_STRICT_KEYWORDS = {"type", "properties", "required", "additionalProperties", "enum", "items"}


@lru_cache
def load_schema() -> dict[str, Any]:
    path = CONTRACT_PATH if CONTRACT_PATH.is_file() else VENDORED_PATH
    return json.loads(path.read_text(encoding="utf-8"))


def _strict(node: Any) -> Any:
    if isinstance(node, dict):
        out: dict[str, Any] = {}
        for key, value in node.items():
            if key == "properties":
                out[key] = {name: _strict(sub) for name, sub in value.items()}
            elif key in _STRICT_KEYWORDS:
                out[key] = _strict(value)
        return out
    if isinstance(node, list):
        return [_strict(item) for item in node]
    return node


@lru_cache
def response_schema() -> dict[str, Any]:
    return _strict(load_schema())


def coerce(data: dict[str, Any]) -> dict[str, Any]:
    """Clamp numbers and truncate strings and lists to the schema limits (models may overrun)."""
    out = copy.deepcopy(data)
    for name, spec in load_schema()["properties"].items():
        value = out.get(name)
        if isinstance(value, str) and "maxLength" in spec:
            out[name] = value[: spec["maxLength"]]
        elif isinstance(value, list):
            items = spec.get("items", {})
            if "enum" in items:
                value = [v for v in value if v in items["enum"]]
            if "maxLength" in items:
                value = [v[: items["maxLength"]] if isinstance(v, str) else v for v in value]
            seen: list[Any] = []
            for v in value:
                if v not in seen:
                    seen.append(v)
            out[name] = seen[: spec.get("maxItems", len(seen))]
        elif isinstance(value, int | float) and not isinstance(value, bool):
            if "minimum" in spec:
                value = max(spec["minimum"], value)
            if "maximum" in spec:
                value = min(spec["maximum"], value)
            out[name] = int(value) if spec.get("type") == "integer" else float(value)
    return out


def validate(data: dict[str, Any]) -> dict[str, Any]:
    coerced = coerce(data)
    jsonschema.validate(coerced, load_schema())
    return coerced


def prepare_image(image_jpeg: bytes, long_edge: int = MODEL_LONG_EDGE) -> bytes:
    """Guarantee at most `long_edge` px JPEG (the pipeline normally sends it already sized)."""
    with Image.open(io.BytesIO(image_jpeg)) as img:
        if img.format == "JPEG" and max(img.size) <= long_edge:
            return image_jpeg
        rgb = img.convert("RGB")
        rgb.thumbnail((long_edge, long_edge), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        rgb.save(buf, "JPEG", quality=85)
        return buf.getvalue()


def _retryable(exc: BaseException) -> bool:
    import openai

    if isinstance(exc, openai.RateLimitError | openai.APITimeoutError | openai.APIConnectionError):
        return True
    if isinstance(exc, openai.APIStatusError):
        return exc.status_code == 429 or exc.status_code >= 500
    return isinstance(exc, asyncio.TimeoutError)


def _usage(response: Any) -> IngestUsage:
    usage = getattr(response, "usage", None)
    details = getattr(usage, "completion_tokens_details", None) if usage else None
    return IngestUsage(
        verbalizerCalls=1,
        inputTokens=int(getattr(usage, "prompt_tokens", 0) or 0),
        outputTokens=int(getattr(usage, "completion_tokens", 0) or 0),
        reasoningTokens=int(getattr(details, "reasoning_tokens", 0) or 0) if details else 0,
    )


class AoaiVerbalizer:
    def __init__(
        self,
        client: Any,
        *,
        deployment: str,
        effort: str,
        fallback_deployment: str,
        fallback_effort: str,
        sleep: Any = asyncio.sleep,
    ) -> None:
        self._client = client
        self._primary = (deployment, effort)
        self._fallback = (fallback_deployment, fallback_effort)
        self._sleep = sleep

    def _messages(self, image_jpeg: bytes, slot: str) -> list[dict[str, Any]]:
        data_url = "data:image/jpeg;base64," + base64.b64encode(image_jpeg).decode("ascii")
        return [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_prompt(slot)},
                    {"type": "image_url", "image_url": {"url": data_url, "detail": "high"}},
                ],
            },
        ]

    async def _call(
        self, deployment: str, effort: str, messages: list[dict[str, Any]], user: str
    ) -> tuple[dict[str, Any], IngestUsage]:
        async with model_slot():
            response = await self._client.chat.completions.create(
                model=deployment,
                messages=messages,
                reasoning_effort=effort,
                max_completion_tokens=MAX_COMPLETION_TOKENS,
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": SCHEMA_NAME,
                        "strict": True,
                        "schema": response_schema(),
                    },
                },
                user=user,
            )
        usage = _usage(response)
        content = response.choices[0].message.content or ""
        return validate(json.loads(content)), usage

    async def _attempts(
        self, deployment: str, effort: str, messages: list[dict[str, Any]], user: str
    ) -> tuple[dict[str, Any], IngestUsage]:
        spent = IngestUsage()
        for attempt in range(RETRIES + 1):
            try:
                data, usage = await self._call(deployment, effort, messages, user)
                usage.add(spent)
                return data, usage
            except Exception as exc:
                if not _retryable(exc) or attempt == RETRIES:
                    raise _Failed(spent) from exc
                logger.warning("verbalizer %s retry %d: %s", deployment, attempt + 1, type(exc))
                await self._sleep(BACKOFF_SECONDS[min(attempt, len(BACKOFF_SECONDS) - 1)])
        raise AssertionError("unreachable")

    async def describe(self, image_jpeg: bytes, *, slot: str, user: str) -> Verbalization:
        messages = self._messages(prepare_image(image_jpeg), slot)
        deployment, effort = self._primary
        try:
            data, usage = await self._attempts(deployment, effort, messages, user)
            return Verbalization(
                data=data,
                deployment=deployment,
                model=DEPLOYMENT_MODELS.get(deployment, deployment),
                effort=effort,
                usage=usage,
            )
        except _Failed as primary_failure:
            logger.warning("verbalizer falling back from %s", deployment)
            spent = primary_failure.spent
        fb_deployment, fb_effort = self._fallback
        try:
            data, usage = await self._attempts(fb_deployment, fb_effort, messages, user)
        except _Failed as exc:
            raise RuntimeError("chat and chat-fallback unavailable") from exc.__cause__
        usage.add(spent)
        usage.fallbackCalls += 1
        return Verbalization(
            data=data,
            deployment=fb_deployment,
            model=DEPLOYMENT_MODELS.get(fb_deployment, fb_deployment),
            effort=fb_effort,
            fallback_used=True,
            usage=usage,
        )


class _Failed(Exception):
    def __init__(self, spent: IngestUsage) -> None:
        super().__init__("deployment failed")
        self.spent = spent
