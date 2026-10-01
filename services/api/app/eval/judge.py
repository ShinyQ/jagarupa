"""Independent judge (feature 016 T029, FR-022 to FR-024, research R8).

Deployment `vision-judge` (gpt-6-sol) at effort `high` only; prompt `eval-judge.v1` (versioned,
distinct from every Guardian prompt). Input: the primary final composed asset (downscaled to 1024 px
JPEG), the brief facts, the rubric criteria and the Slop Detector criteria; never Guardian findings,
scores or verdicts. Output validates against the strict `independent-judgment.v1` schema; invalid
output is retried once, then the result is recorded as unjudged (None).
"""

from __future__ import annotations

import io
import json
import logging
import time
from functools import lru_cache
from typing import TYPE_CHECKING, Any

import yaml
from pydantic import ValidationError

from app.core.config import SERVICE_ROOT
from app.eval.config import EVAL_ROOT, MetricsConfig
from app.eval.models import IndependentJudgment, Judgment

if TYPE_CHECKING:
    from app.campaign.agents import StructuredChat
    from app.core.config import Settings

logger = logging.getLogger(__name__)

PROMPT_ID = "eval-judge.v1"
PROMPT_PATH = EVAL_ROOT / "prompts" / f"{PROMPT_ID}.md"
JUDGE_DEPLOYMENT = "vision-judge"
JUDGE_EFFORT = "high"
MAX_EDGE = 1024
# Keys of the judge input; Guardian outputs are never among them (FR-023, checked in tests).
INPUT_KEYS = ("brief", "rubric", "slop", "passMarks")


@lru_cache
def prompt_text() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def _criteria(path: str, key: str | None) -> list[dict[str, Any]]:
    with (SERVICE_ROOT / "config" / path).open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    return data.get(key) if key else data  # type: ignore[return-value]


@lru_cache
def rubric_criteria() -> list[dict[str, Any]]:
    brand = _criteria("guardian_criteria.yaml", "brand") or {}
    return [{"criterionId": cid, "rubric": "brand"} for cid in brand]


@lru_cache
def slop_criteria() -> list[dict[str, Any]]:
    return [
        {
            "criterionId": c["id"],
            "rubric": "slop",
            "weight": c.get("weight"),
            "guide": c.get("scoring_guide") or {},
        }
        for c in _criteria("slop_detector.yaml", "criteria") or []
    ]


def downscale(image: bytes, max_edge: int = MAX_EDGE) -> bytes:
    from PIL import Image

    with Image.open(io.BytesIO(image)) as img:
        img = img.convert("RGB")
        img.thumbnail((max_edge, max_edge))
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=88)
        return out.getvalue()


def build_input(
    brief_facts: dict[str, Any],
    rubric: list[dict[str, Any]],
    slop: list[dict[str, Any]],
    pass_marks: dict[str, float],
) -> dict[str, Any]:
    return {
        "brief": brief_facts,
        "rubric": rubric,
        "slop": slop,
        "passMarks": {"brand": pass_marks.get("brand", 75), "slop": pass_marks.get("slop", 75)},
    }


def brief_facts(item: dict[str, Any], product: dict[str, Any]) -> dict[str, Any]:
    """Seller-visible facts of a golden brief (no ids, no prompts)."""
    b = item["brief"]
    return {
        "goal": b["goal"],
        "occasion": b["occasion"],
        "channels": b["channels"],
        "priceNormalIdr": b["priceNormalIdr"],
        "pricePromoIdr": b["pricePromoIdr"],
        "discountPct": b["discountPct"],
        "claims": b["claims"],
        "languages": b["languages"],
        "productName": product.get("name"),
        "productCategory": product.get("category"),
        "halalMarkAllowed": item["expected"]["halalAllowed"],
    }


def apply_pass_marks(judgment: IndependentJudgment, marks: dict[str, float]) -> bool:
    return (
        judgment.brandScore >= marks.get("brand", 75)
        and judgment.slopScore >= marks.get("slop", 75)
        and not judgment.forbidden.any
    )


class IndependentJudge:
    def __init__(self, chat: StructuredChat | None, settings: Settings, cfg: MetricsConfig) -> None:
        if settings.eval_judge_deployment != JUDGE_DEPLOYMENT:
            raise ValueError("the independent judge uses the vision-judge deployment only")
        self.chat = chat
        self.cfg = cfg
        self.deployment = settings.eval_judge_deployment

    @property
    def available(self) -> bool:
        return self.chat is not None

    async def score(
        self,
        image: bytes,
        facts: dict[str, Any],
        rubric: list[dict[str, Any]] | None = None,
        slop: list[dict[str, Any]] | None = None,
    ) -> Judgment | None:
        if self.chat is None:
            return None
        from app.campaign.agents import image_part, text_part

        payload = build_input(
            facts,
            rubric if rubric is not None else rubric_criteria(),
            slop if slop is not None else slop_criteria(),
            self.cfg.pass_marks,
        )
        content = [
            text_part(json.dumps(payload, ensure_ascii=False)),
            image_part(downscale(image), "image/jpeg"),
        ]
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": prompt_text()},
            {"role": "user", "content": content},
        ]
        started = time.monotonic()
        tokens = {"inputTokens": 0, "outputTokens": 0, "reasoningTokens": 0}
        for attempt in range(2):
            try:
                reply = await self.chat.complete(
                    self.deployment, JUDGE_EFFORT, messages, IndependentJudgment, user="svc-eval"
                )
            except Exception as exc:  # noqa: BLE001 - unjudged on any model error (FR-024)
                logger.warning("eval judge call failed: %s", type(exc).__name__)
                return None
            for key in tokens:
                tokens[key] += int(getattr(reply.usage, key, 0) or 0)
            try:
                judgment = IndependentJudgment.model_validate_json(reply.text)
            except (ValidationError, ValueError) as exc:
                logger.warning("eval judge invalid output (attempt %d)", attempt + 1)
                messages = [
                    *messages,
                    {"role": "assistant", "content": reply.text[:4000]},
                    {
                        "role": "user",
                        "content": "The output did not match the schema: "
                        f"{str(exc)[:800]}. Return only the corrected JSON object.",
                    },
                ]
                continue
            passed = apply_pass_marks(judgment, self.cfg.pass_marks)
            data = judgment.model_dump(by_alias=True)
            data.update(
                {
                    "promptVersion": PROMPT_ID,
                    "pass": passed,
                    "latencyMs": int((time.monotonic() - started) * 1000),
                    **tokens,
                }
            )
            return Judgment.model_validate(data)
        return None
