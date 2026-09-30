"""AI adapters without network: verbalizer retries, fallback, usage and strict schema request."""

from __future__ import annotations

import json
from types import SimpleNamespace

import httpx
import openai

from app.library.ai.verbalizer import AoaiVerbalizer, response_schema, validate
from tests.library.ai_fakes import default_verbalization, make_jpeg


class FakeCompletions:
    def __init__(self, failures: dict[str, int]) -> None:
        self.failures = failures
        self.calls: list[dict] = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        model = kwargs["model"]
        if self.failures.get(model, 0) > 0:
            self.failures[model] -= 1
            raise openai.APITimeoutError(request=httpx.Request("POST", "https://aoai.test"))
        data = default_verbalization("photo")
        data["ocrText"] = "x" * 1200
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(data)))],
            usage=SimpleNamespace(
                prompt_tokens=2500,
                completion_tokens=900,
                completion_tokens_details=SimpleNamespace(reasoning_tokens=600),
            ),
        )


def _verbalizer(failures: dict[str, int]):
    completions = FakeCompletions(failures)
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    sleeps: list[float] = []

    async def sleep(seconds: float) -> None:
        sleeps.append(seconds)

    verbalizer = AoaiVerbalizer(
        client,
        deployment="chat",
        effort="xhigh",
        fallback_deployment="chat-fallback",
        fallback_effort="high",
        sleep=sleep,
    )
    return verbalizer, completions, sleeps


async def test_primary_success_records_usage_and_strict_request():
    verbalizer, completions, _ = _verbalizer({})
    result = await verbalizer.describe(make_jpeg(size=(3000, 2000)), slot="photo", user="t-a:r-1")
    assert result.deployment == "chat" and result.model == "gpt-6-luna" and result.effort == "xhigh"
    assert not result.fallback_used
    assert result.usage.verbalizerCalls == 1 and result.usage.reasoningTokens == 600
    assert len(result.data["ocrText"]) == 1000
    call = completions.calls[0]
    assert call["reasoning_effort"] == "xhigh" and call["user"] == "t-a:r-1"
    fmt = call["response_format"]["json_schema"]
    assert fmt["strict"] is True
    assert "maxLength" not in json.dumps(fmt["schema"]) and "$schema" not in fmt["schema"]
    assert fmt["schema"]["additionalProperties"] is False


async def test_falls_back_after_two_retries():
    verbalizer, completions, sleeps = _verbalizer({"chat": 3})
    result = await verbalizer.describe(make_jpeg(), slot="photo", user="t-a:r-1")
    assert [c["model"] for c in completions.calls] == ["chat"] * 3 + ["chat-fallback"]
    assert completions.calls[-1]["reasoning_effort"] == "high"
    assert len(sleeps) == 2
    assert result.fallback_used and result.model == "gpt-6-sol" and result.effort == "high"
    assert result.usage.fallbackCalls == 1


async def test_both_deployments_failing_raises():
    verbalizer, _, _ = _verbalizer({"chat": 3, "chat-fallback": 3})
    try:
        await verbalizer.describe(make_jpeg(), slot="photo", user="t-a:r-1")
    except RuntimeError:
        return
    raise AssertionError("expected RuntimeError")


def test_schema_subset_and_validation():
    schema = response_schema()
    assert set(schema["required"]) == set(schema["properties"])
    assert validate(default_verbalization("logo"))["category"] == "logo"
