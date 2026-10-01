"""016 T066: the independent judge differs from every Guardian prompt, receives no Guardian output,
uses `vision-judge` at effort `high` only, retries invalid output once, then records unjudged."""

from __future__ import annotations

import hashlib
import json

import pytest

from app.campaign.agents import ChatReply, ChatUsage
from app.eval import judge
from app.eval.config import metrics_config
from app.guardian.vision import prompts as guardian_prompts
from tests.conftest import make_settings
from tests.doubles import png_bytes

GUARDIAN_WORDS = ("verdict", "finding", "guardian", "hardGate", "score")


def _guardian_texts() -> list[str]:
    return [v for k, v in vars(guardian_prompts).items() if k.isupper() and isinstance(v, str)]


def test_prompt_is_distinct_from_guardian_prompts():
    text = judge.prompt_text()
    assert judge.PROMPT_ID == "eval-judge.v1" and judge.PROMPT_ID in text
    digest = hashlib.sha256(text.encode()).hexdigest()
    guardian = _guardian_texts()
    assert guardian, "Guardian prompt constants not found"
    assert all(hashlib.sha256(g.encode()).hexdigest() != digest for g in guardian)
    assert all(judge.PROMPT_ID not in g for g in guardian)
    assert "\u2014" not in text


def test_judge_input_has_no_guardian_output():
    payload = judge.build_input(
        {"goal": "promo"}, judge.rubric_criteria(), judge.slop_criteria(), {"brand": 75}
    )
    assert tuple(payload) == judge.INPUT_KEYS
    assert not any(w in json.dumps(payload["brief"]) for w in GUARDIAN_WORDS)


class FakeChat:
    def __init__(self, replies: list[str]) -> None:
        self.replies = replies
        self.calls: list[tuple[str, str, list]] = []

    async def complete(self, deployment, effort, messages, output, *, user, middleware=None):
        self.calls.append((deployment, effort, messages))
        return ChatReply(self.replies.pop(0), ChatUsage(1, 900, 150, 400))


def _valid(brand=82, slop=79) -> str:
    return json.dumps(
        {
            "promptVersion": "eval-judge.v1",
            "criteria": [
                {"criterionId": "imagery_style", "rubric": "brand", "score": 4, "evidence": "ok"}
            ],
            "brandScore": brand,
            "slopScore": slop,
            "pass": False,
            "forbidden": {
                "competitorMark": False,
                "realPersonLikeness": False,
                "misleadingClaim": False,
                "unsafeContent": False,
            },
            "notes": "",
        }
    )


async def test_vision_judge_high_retry_and_pass_marks():
    chat = FakeChat(["not json", _valid()])
    j = judge.IndependentJudge(chat, make_settings(), metrics_config())
    result = await j.score(png_bytes(64, 64), {"goal": "promo", "claims": []})
    assert result is not None and result.passed is True  # pass marks 75/75 applied in code
    assert [(d, e) for d, e, _ in chat.calls] == [("vision-judge", "high")] * 2
    assert result.inputTokens == 1800 and result.promptVersion == "eval-judge.v1"
    sent = json.dumps(chat.calls[0][2][1]["content"][0])
    assert not any(w in sent.lower() for w in ("verdict", "finding", "hardgate"))


async def test_invalid_twice_is_unjudged_and_astra_is_refused():
    j = judge.IndependentJudge(FakeChat(["{}", "{}"]), make_settings(), metrics_config())
    assert await j.score(png_bytes(), {"goal": "promo"}) is None
    with pytest.raises(ValueError):
        make_settings(eval_judge_deployment="gpt-6-astra")
